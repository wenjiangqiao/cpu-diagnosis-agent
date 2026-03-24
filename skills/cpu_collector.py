"""
CPU数据采集Skill - 收集服务器CPU使用情况和性能指标
"""

import json
import time
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, asdict
from datetime import datetime

from .base_skill import BaseSkill, SkillResult, SkillStatus
from .ssh_client import SSHClient


@dataclass
class CPUInfo:
    """CPU信息数据结构"""
    # 基础信息
    model: str = ""
    cores_physical: int = 0
    cores_logical: int = 0
    architecture: str = ""
    
    # 使用率
    usage_percent: float = 0.0
    usage_per_core: List[float] = None
    
    # 负载
    load_avg_1m: float = 0.0
    load_avg_5m: float = 0.0
    load_avg_15m: float = 0.0
    
    # 时间数据
    user_time: float = 0.0
    system_time: float = 0.0
    idle_time: float = 0.0
    iowait_time: float = 0.0
    
    # 频率
    cpu_mhz: float = 0.0
    
    # 温度 (如果可用)
    temperature: Optional[float] = None
    
    # 采集时间
    timestamp: str = ""
    
    def __post_init__(self):
        if self.usage_per_core is None:
            self.usage_per_core = []
        if not self.timestamp:
            self.timestamp = datetime.now().isoformat()
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class CPUHistory:
    """CPU历史数据"""
    samples: List[CPUInfo]
    
    def __init__(self):
        self.samples = []
    
    def add_sample(self, info: CPUInfo):
        self.samples.append(info)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "samples": [s.to_dict() for s in self.samples],
            "count": len(self.samples),
            "duration": self.get_duration()
        }
    
    def get_duration(self) -> float:
        """获取采集总时长(秒)"""
        if len(self.samples) < 2:
            return 0.0
        return len(self.samples) * 2  # 假设2秒间隔


class CPUCollector(BaseSkill):
    """
    CPU数据采集Skill
    
    收集CPU使用率、负载、频率、温度等指标。
    支持单次采集和持续监控模式。
    """
    
    def __init__(self):
        super().__init__(
            name="CPUCollector",
            description="CPU性能指标采集和分析"
        )
        self.history = CPUHistory()
    
    def _parse_cpu_info(self, stdout: str) -> CPUInfo:
        """解析CPU信息命令输出"""
        info = CPUInfo()
        lines = stdout.strip().split('\n')
        
        for line in lines:
            if ':' in line:
                key, value = line.split(':', 1)
                key = key.strip()
                value = value.strip()
                
                if key == 'model name':
                    info.model = value
                elif key == 'CPU(s)':
                    info.cores_logical = int(value)
                elif key == 'Core(s) per socket':
                    info.cores_physical = int(value)
                elif key == 'Architecture':
                    info.architecture = value
                elif key == 'CPU MHz':
                    try:
                        info.cpu_mhz = float(value)
                    except:
                        pass
        
        return info
    
    def _parse_cpu_usage(self, stdout: str) -> Dict[str, Any]:
        """解析CPU使用率"""
        lines = stdout.strip().split('\n')
        usage_data = {
            "overall": 0.0,
            "per_core": []
        }
        
        for line in lines:
            if line.startswith('cpu '):
                parts = line.split()
                if len(parts) >= 5:
                    user = float(parts[1])
                    nice = float(parts[2])
                    system = float(parts[3])
                    idle = float(parts[4])
                    total = user + nice + system + idle
                    if total > 0:
                        usage_data["overall"] = 100.0 * (1 - idle / total)
            elif line.startswith('cpu') and line[3].isdigit():
                parts = line.split()
                if len(parts) >= 5:
                    user = float(parts[1])
                    nice = float(parts[2])
                    system = float(parts[3])
                    idle = float(parts[4])
                    total = user + nice + system + idle
                    if total > 0:
                        core_usage = 100.0 * (1 - idle / total)
                        usage_data["per_core"].append(core_usage)
        
        return usage_data
    
    def _parse_load_avg(self, stdout: str) -> Dict[str, float]:
        """解析负载平均值"""
        parts = stdout.strip().split()
        if len(parts) >= 3:
            return {
                "1m": float(parts[0]),
                "5m": float(parts[1]),
                "15m": float(parts[2])
            }
        return {"1m": 0.0, "5m": 0.0, "15m": 0.0}
    
    def _parse_sensors(self, stdout: str) -> Optional[float]:
        """解析温度传感器数据"""
        try:
            lines = stdout.strip().split('\n')
            temps = []
            for line in lines:
                if 'Core' in line or 'Package' in line:
                    # 提取温度值
                    import re
                    matches = re.findall(r'\+?(\d+\.?\d*)°C', line)
                    if matches:
                        temps.append(float(matches[0]))
            if temps:
                return max(temps)  # 返回最高温度
        except:
            pass
        return None
    
    def collect_once(self, ssh_client: SSHClient) -> SkillResult:
        """
        单次采集CPU信息
        
        Args:
            ssh_client: SSH客户端实例
            
        Returns:
            SkillResult: 采集结果
        """
        start_time = time.time()
        
        try:
            # 1. 获取CPU基本信息
            result = ssh_client.execute_command("lscpu")
            if result.is_failed():
                return result
            cpu_info = self._parse_cpu_info(result.data.get("stdout", ""))
            
            # 2. 获取CPU使用率 (需要两次采样计算差值)
            result1 = ssh_client.execute_command("cat /proc/stat | head -20")
            if result1.is_failed():
                return result1
            time.sleep(1)  # 1秒间隔
            result2 = ssh_client.execute_command("cat /proc/stat | head -20")
            if result2.is_failed():
                return result2
            
            usage_data = self._parse_cpu_usage(result2.data.get("stdout", ""))
            cpu_info.usage_percent = round(usage_data["overall"], 2)
            cpu_info.usage_per_core = [round(x, 2) for x in usage_data["per_core"]]
            
            # 3. 获取负载平均值
            result = ssh_client.execute_command("cat /proc/loadavg")
            if result.is_success():
                load_data = self._parse_load_avg(result.data.get("stdout", ""))
                cpu_info.load_avg_1m = load_data["1m"]
                cpu_info.load_avg_5m = load_data["5m"]
                cpu_info.load_avg_15m = load_data["15m"]
            
            # 4. 尝试获取温度
            result = ssh_client.execute_command("sensors 2>/dev/null || echo 'N/A'")
            if result.is_success():
                temp = self._parse_sensors(result.data.get("stdout", ""))
                cpu_info.temperature = temp
            
            execution_time = time.time() - start_time
            
            return SkillResult(
                skill_name=self.name,
                status=SkillStatus.SUCCESS,
                data=cpu_info.to_dict(),
                message=f"CPU信息采集成功: {cpu_info.usage_percent}%",
                execution_time=execution_time
            )
            
        except Exception as e:
            return self.format_error_result(f"采集失败: {str(e)}")
    
    def collect_history(
        self, 
        ssh_client: SSHClient, 
        samples: int = 10,
        interval: int = 2
    ) -> SkillResult:
        """
        持续采集CPU历史数据
        
        Args:
            ssh_client: SSH客户端实例
            samples: 采样次数
            interval: 采样间隔(秒)
            
        Returns:
            SkillResult: 历史数据结果
        """
        self.logger.info(f"开始采集CPU历史数据: {samples}次, 间隔{interval}秒")
        
        self.history = CPUHistory()
        start_time = time.time()
        
        for i in range(samples):
            self.logger.debug(f"采集第 {i+1}/{samples} 次")
            result = self.collect_once(ssh_client)
            
            if result.is_success():
                cpu_info = CPUInfo(**result.data)
                self.history.add_sample(cpu_info)
            else:
                self.logger.warning(f"第 {i+1} 次采集失败: {result.error}")
            
            if i < samples - 1:
                time.sleep(interval)
        
        execution_time = time.time() - start_time
        
        # 计算统计数据
        if self.history.samples:
            usages = [s.usage_percent for s in self.history.samples]
            avg_usage = sum(usages) / len(usages)
            max_usage = max(usages)
            min_usage = min(usages)
            
            stats = {
                "average_usage": round(avg_usage, 2),
                "max_usage": round(max_usage, 2),
                "min_usage": round(min_usage, 2),
                "trend": "rising" if usages[-1] > usages[0] else "falling" if usages[-1] < usages[0] else "stable"
            }
        else:
            stats = {}
        
        return SkillResult(
            skill_name=self.name,
            status=SkillStatus.SUCCESS,
            data={
                "history": self.history.to_dict(),
                "statistics": stats
            },
            message=f"历史数据采集完成: {len(self.history.samples)} 个样本",
            execution_time=execution_time
        )
    
    def get_top_cpu_processes(
        self, 
        ssh_client: SSHClient, 
        n: int = 10
    ) -> SkillResult:
        """
        获取CPU占用最高的进程
        
        Args:
            ssh_client: SSH客户端实例
            n: 返回进程数量
            
        Returns:
            SkillResult: 进程列表
        """
        cmd = f"ps aux --sort=-%cpu | head -{n + 1} | tail -{n}"
        result = ssh_client.execute_command(cmd)
        
        if result.is_failed():
            return result
        
        # 解析进程信息
        processes = []
        lines = result.data.get("stdout", "").strip().split('\n')
        
        for line in lines:
            parts = line.split()
            if len(parts) >= 11:
                processes.append({
                    "user": parts[0],
                    "pid": parts[1],
                    "cpu_percent": parts[2],
                    "mem_percent": parts[3],
                    "vsz": parts[4],
                    "rss": parts[5],
                    "tty": parts[6],
                    "stat": parts[7],
                    "start": parts[8],
                    "time": parts[9],
                    "command": " ".join(parts[10:])
                })
        
        return SkillResult(
            skill_name=self.name,
            status=SkillStatus.SUCCESS,
            data={"processes": processes, "count": len(processes)},
            message=f"获取到 {len(processes)} 个高CPU进程"
        )
    
    def execute(self, **kwargs) -> SkillResult:
        """
        Skill统一执行接口
        
        Args:
            action: 操作类型 (collect_once, collect_history, top_processes)
            ssh_client: SSH客户端
            **kwargs: 其他参数
            
        Returns:
            SkillResult: 执行结果
        """
        ssh_client = kwargs.get("ssh_client")
        if not ssh_client:
            return self.format_error_result("缺少ssh_client参数")
        
        action = kwargs.get("action", "collect_once")
        
        if action == "collect_once":
            return self.collect_once(ssh_client)
        
        elif action == "collect_history":
            return self.collect_history(
                ssh_client,
                samples=kwargs.get("samples", 10),
                interval=kwargs.get("interval", 2)
            )
        
        elif action == "top_processes":
            return self.get_top_cpu_processes(
                ssh_client,
                n=kwargs.get("n", 10)
            )
        
        else:
            return self.format_error_result(f"未知操作: {action}")
