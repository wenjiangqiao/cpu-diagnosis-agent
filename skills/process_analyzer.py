"""
进程分析Skill - 分析高CPU占用进程和异常进程
"""

import re
import json
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, asdict
from datetime import datetime

from .base_skill import BaseSkill, SkillResult, SkillStatus
from .ssh_client import SSHClient


@dataclass
class ProcessInfo:
    """进程信息数据结构"""
    pid: str = ""
    user: str = ""
    cpu_percent: float = 0.0
    mem_percent: float = 0.0
    vsz: str = ""
    rss: str = ""
    tty: str = ""
    stat: str = ""
    start_time: str = ""
    cpu_time: str = ""
    command: str = ""
    
    # 详细信息
    threads: int = 0
    priority: int = 0
    nice: int = 0
    
    # 分析结果
    is_system_process: bool = False
    risk_level: str = "low"  # low, medium, high
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ThreadInfo:
    """线程信息"""
    tid: str
    cpu_percent: float
    state: str
    name: str


class ProcessAnalyzer(BaseSkill):
    """
    进程分析Skill
    
    分析高CPU进程、异常进程、线程等，识别潜在问题。
    """
    
    # 系统进程模式
    SYSTEM_PROCESS_PATTERNS = [
        r'^\[',  # 内核线程
        r'systemd',
        r'kworker',
        r'ksoftirqd',
        r'migration',
        r'watchdog',
        r'rcu_',
    ]
    
    # 可疑进程模式
    SUSPICIOUS_PATTERNS = [
        r'miner',  # 挖矿程序
        r'xmr',
        r'crypto',
        r'pool\.',
        r'mining',
    ]
    
    def __init__(self):
        super().__init__(
            name="ProcessAnalyzer",
            description="进程分析和异常检测"
        )
    
    def _is_system_process(self, command: str) -> bool:
        """判断是否为系统进程"""
        for pattern in self.SYSTEM_PROCESS_PATTERNS:
            if re.search(pattern, command, re.IGNORECASE):
                return True
        return False
    
    def _check_risk_level(self, process: ProcessInfo) -> str:
        """检查进程风险等级"""
        # 检查可疑模式
        cmd_lower = process.command.lower()
        for pattern in self.SUSPICIOUS_PATTERNS:
            if re.search(pattern, cmd_lower):
                return "high"
        
        # 检查CPU异常高
        if process.cpu_percent > 90:
            return "high"
        elif process.cpu_percent > 50:
            return "medium"
        
        # 检查异常用户
        if process.user not in ['root', 'www-data', 'mysql', 'postgres']:
            if process.cpu_percent > 30:
                return "medium"
        
        return "low"
    
    def _parse_ps_output(self, stdout: str) -> List[ProcessInfo]:
        """解析ps命令输出"""
        processes = []
        lines = stdout.strip().split('\n')
        
        for line in lines:
            parts = line.split(None, 10)  # 最多分割10次
            if len(parts) >= 11:
                try:
                    proc = ProcessInfo(
                        user=parts[0],
                        pid=parts[1],
                        cpu_percent=float(parts[2]),
                        mem_percent=float(parts[3]),
                        vsz=parts[4],
                        rss=parts[5],
                        tty=parts[6],
                        stat=parts[7],
                        start_time=parts[8],
                        cpu_time=parts[9],
                        command=parts[10]
                    )
                    proc.is_system_process = self._is_system_process(proc.command)
                    proc.risk_level = self._check_risk_level(proc)
                    processes.append(proc)
                except (ValueError, IndexError):
                    continue
        
        return processes
    
    def get_high_cpu_processes(
        self, 
        ssh_client: SSHClient, 
        threshold: float = 10.0,
        limit: int = 20
    ) -> SkillResult:
        """
        获取高CPU进程
        
        Args:
            ssh_client: SSH客户端
            threshold: CPU使用率阈值(%)
            limit: 返回进程数量
            
        Returns:
            SkillResult: 进程列表
        """
        cmd = f"ps aux --sort=-%cpu | awk '$3 > {threshold}' | head -{limit}"
        result = ssh_client.execute_command(cmd)
        
        if result.is_failed():
            return result
        
        processes = self._parse_ps_output(result.data.get("stdout", ""))
        
        # 分类统计
        user_procs = [p for p in processes if not p.is_system_process]
        system_procs = [p for p in processes if p.is_system_process]
        high_risk = [p for p in processes if p.risk_level == "high"]
        
        return SkillResult(
            skill_name=self.name,
            status=SkillStatus.SUCCESS,
            data={
                "processes": [p.to_dict() for p in processes],
                "total_count": len(processes),
                "user_processes": len(user_procs),
                "system_processes": len(system_procs),
                "high_risk_count": len(high_risk),
                "threshold": threshold
            },
            message=f"发现 {len(processes)} 个高CPU进程 (>{threshold}%)"
        )
    
    def analyze_process_tree(
        self, 
        ssh_client: SSHClient, 
        pid: str
    ) -> SkillResult:
        """
        分析进程树
        
        Args:
            ssh_client: SSH客户端
            pid: 进程ID
            
        Returns:
            SkillResult: 进程树信息
        """
        # 获取进程树
        cmd = f"pstree -p {pid} 2>/dev/null || ps -ef --forest | grep -A 10 ' {pid} '"  
        result = ssh_client.execute_command(cmd)
        
        if result.is_failed():
            return result
        
        tree_output = result.data.get("stdout", "")
        
        # 获取进程详细信息
        cmd = f"ps -p {pid} -o pid,ppid,uid,user,tty,stat,time,cmd"
        result = ssh_client.execute_command(cmd)
        
        process_detail = result.data.get("stdout", "") if result.is_success() else ""
        
        # 获取进程环境变量
        cmd = f"cat /proc/{pid}/environ 2>/dev/null | tr '\\0' '\\n' | head -20"
        result = ssh_client.execute_command(cmd)
        environ = result.data.get("stdout", "") if result.is_success() else ""
        
        # 获取进程打开的文件
        cmd = f"lsof -p {pid} 2>/dev/null | head -30"
        result = ssh_client.execute_command(cmd)
        open_files = result.data.get("stdout", "") if result.is_success() else ""
        
        return SkillResult(
            skill_name=self.name,
            status=SkillStatus.SUCCESS,
            data={
                "pid": pid,
                "process_tree": tree_output,
                "process_detail": process_detail,
                "environment": environ,
                "open_files": open_files
            },
            message=f"进程 {pid} 分析完成"
        )
    
    def get_thread_info(
        self, 
        ssh_client: SSHClient, 
        pid: str
    ) -> SkillResult:
        """
        获取进程线程信息
        
        Args:
            ssh_client: SSH客户端
            pid: 进程ID
            
        Returns:
            SkillResult: 线程信息
        """
        cmd = f"ps -T -p {pid} -o tid,comm,pcpu,stat"
        result = ssh_client.execute_command(cmd)
        
        if result.is_failed():
            return result
        
        threads = []
        lines = result.data.get("stdout", "").strip().split('\n')
        
        # 跳过标题行
        for line in lines[1:]:
            parts = line.split()
            if len(parts) >= 4:
                threads.append({
                    "tid": parts[0],
                    "name": parts[1],
                    "cpu_percent": parts[2],
                    "state": parts[3]
                })
        
        # 计算每个线程的CPU时间
        total_cpu = sum(float(t["cpu_percent"]) for t in threads if t["cpu_percent"].replace('.','').isdigit())
        
        return SkillResult(
            skill_name=self.name,
            status=SkillStatus.SUCCESS,
            data={
                "pid": pid,
                "threads": threads,
                "thread_count": len(threads),
                "total_thread_cpu": round(total_cpu, 2)
            },
            message=f"进程 {pid} 有 {len(threads)} 个线程"
        )
    
    def check_zombie_processes(self, ssh_client: SSHClient) -> SkillResult:
        """
        检查僵尸进程
        
        Args:
            ssh_client: SSH客户端
            
        Returns:
            SkillResult: 僵尸进程信息
        """
        cmd = "ps aux | grep 'Z' | grep -v grep"
        result = ssh_client.execute_command(cmd)
        
        zombies = []
        if result.is_success():
            lines = result.data.get("stdout", "").strip().split('\n')
            for line in lines:
                if line.strip():
                    parts = line.split()
                    if len(parts) >= 11:
                        zombies.append({
                            "user": parts[0],
                            "pid": parts[1],
                            "ppid": parts[2] if len(parts) > 2 else "N/A",
                            "command": " ".join(parts[10:])
                        })
        
        # 获取僵尸进程数量统计
        cmd = "ps aux | grep -c 'Z'"
        result = ssh_client.execute_command(cmd)
        zombie_count = 0
        if result.is_success():
            try:
                zombie_count = int(result.data.get("stdout", "0").strip())
            except:
                pass
        
        status = SkillStatus.SUCCESS
        message = f"发现 {len(zombies)} 个僵尸进程"
        if len(zombies) > 10:
            status = SkillStatus.PARTIAL
            message += " (建议清理)"
        
        return SkillResult(
            skill_name=self.name,
            status=status,
            data={
                "zombie_processes": zombies,
                "zombie_count": len(zombies),
                "needs_attention": len(zombies) > 10
            },
            message=message
        )
    
    def analyze_io_wait(self, ssh_client: SSHClient) -> SkillResult:
        """
        分析IO等待相关进程
        
        Args:
            ssh_client: SSH客户端
            
        Returns:
            SkillResult: IO分析结果
        """
        # 获取处于D状态(不可中断睡眠)的进程
        cmd = "ps aux | awk '$8 ~ /^D/ {print}'"
        result = ssh_client.execute_command(cmd)
        
        d_state_procs = []
        if result.is_success():
            lines = result.data.get("stdout", "").strip().split('\n')
            for line in lines:
                if line.strip():
                    parts = line.split(None, 10)
                    if len(parts) >= 11:
                        d_state_procs.append({
                            "user": parts[0],
                            "pid": parts[1],
                            "cpu": parts[2],
                            "mem": parts[3],
                            "stat": parts[7],
                            "command": parts[10]
                        })
        
        # 获取IO统计
        cmd = "iostat -x 1 2 2>/dev/null || echo 'iostat not available'"
        result = ssh_client.execute_command(cmd)
        iostat = result.data.get("stdout", "") if result.is_success() else ""
        
        return SkillResult(
            skill_name=self.name,
            status=SkillStatus.SUCCESS,
            data={
                "d_state_processes": d_state_procs,
                "d_state_count": len(d_state_procs),
                "iostat": iostat,
                "has_io_issue": len(d_state_procs) > 5
            },
            message=f"发现 {len(d_state_procs)} 个D状态进程"
        )
    
    def execute(self, **kwargs) -> SkillResult:
        """
        Skill统一执行接口
        
        Args:
            action: 操作类型
            ssh_client: SSH客户端
            **kwargs: 其他参数
            
        Returns:
            SkillResult: 执行结果
        """
        ssh_client = kwargs.get("ssh_client")
        if not ssh_client:
            return self.format_error_result("缺少ssh_client参数")
        
        action = kwargs.get("action", "high_cpu")
        
        if action == "high_cpu":
            return self.get_high_cpu_processes(
                ssh_client,
                threshold=kwargs.get("threshold", 10.0),
                limit=kwargs.get("limit", 20)
            )
        
        elif action == "process_tree":
            pid = kwargs.get("pid")
            if not pid:
                return self.format_error_result("缺少pid参数")
            return self.analyze_process_tree(ssh_client, pid)
        
        elif action == "threads":
            pid = kwargs.get("pid")
            if not pid:
                return self.format_error_result("缺少pid参数")
            return self.get_thread_info(ssh_client, pid)
        
        elif action == "zombies":
            return self.check_zombie_processes(ssh_client)
        
        elif action == "io_wait":
            return self.analyze_io_wait(ssh_client)
        
        else:
            return self.format_error_result(f"未知操作: {action}")
