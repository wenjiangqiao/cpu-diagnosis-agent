"""
系统信息Skill - 获取服务器基础信息
"""

import re
import json
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict, field

from .base_skill import BaseSkill, SkillResult, SkillStatus
from .ssh_client import SSHClient


@dataclass
class SystemInfoData:
    """系统信息数据结构"""
    # 主机信息
    hostname: str = ""
    os_info: str = ""
    kernel_version: str = ""
    uptime: str = ""
    uptime_seconds: int = 0
    
    # 硬件信息
    cpu_model: str = ""
    cpu_cores: int = 0
    memory_total: str = ""
    memory_available: str = ""
    disk_info: List[Dict] = field(default_factory=list)
    
    # 资源使用
    load_average: List[float] = field(default_factory=list)
    
    # 时间
    current_time: str = ""
    timezone: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class SystemInfo(BaseSkill):
    """
    系统信息Skill
    
    获取服务器的基础系统信息，用于诊断上下文。
    """
    
    def __init__(self):
        super().__init__(
            name="SystemInfo",
            description="系统基础信息收集"
        )
    
    def _parse_uptime(self, stdout: str) -> Dict[str, Any]:
        """解析uptime输出"""
        # 格式: 14:30:00 up 5 days, 3:25, 2 users, load average: 0.52, 0.58, 0.59
        result = {
            "uptime_str": "",
            "uptime_seconds": 0,
            "users": 0,
            "load_average": [0.0, 0.0, 0.0]
        }
        
        # 提取uptime字符串
        up_match = re.search(r'up\s+(.+?),\s+\d+\s+user', stdout)
        if up_match:
            result["uptime_str"] = up_match.group(1)
        
        # 提取用户数
        users_match = re.search(r'(\d+)\s+user', stdout)
        if users_match:
            result["users"] = int(users_match.group(1))
        
        # 提取负载
        load_match = re.search(r'load average[s]?:\s+([\d.]+),?\s*([\d.]+)?,?\s*([\d.]+)?', stdout)
        if load_match:
            loads = []
            for i in range(1, 4):
                val = load_match.group(i)
                loads.append(float(val) if val else 0.0)
            result["load_average"] = loads
        
        return result
    
    def _parse_memory_info(self, stdout: str) -> Dict[str, str]:
        """解析内存信息"""
        memory = {
            "total": "N/A",
            "used": "N/A",
            "free": "N/A",
            "available": "N/A",
            "buffers": "N/A",
            "cached": "N/A"
        }
        
        for line in stdout.split('\n'):
            if line.startswith('Mem:'):
                parts = line.split()
                if len(parts) >= 4:
                    memory["total"] = f"{int(parts[1]) // 1024} MB"
                    memory["used"] = f"{int(parts[2]) // 1024} MB"
                    memory["free"] = f"{int(parts[3]) // 1024} MB"
                    if len(parts) >= 7:
                        memory["buffers"] = f"{int(parts[5]) // 1024} MB"
                        memory["cached"] = f"{int(parts[6]) // 1024} MB"
            elif line.startswith('MemAvailable:'):
                parts = line.split()
                if len(parts) >= 2:
                    memory["available"] = f"{int(parts[1]) // 1024} MB"
        
        return memory
    
    def _parse_disk_info(self, stdout: str) -> List[Dict]:
        """解析磁盘信息"""
        disks = []
        lines = stdout.strip().split('\n')
        
        # 跳过标题行
        for line in lines[1:]:
            parts = line.split()
            if len(parts) >= 6:
                filesystem = parts[0]
                size = parts[1]
                used = parts[2]
                available = parts[3]
                use_percent = parts[4]
                mounted_on = parts[5]
                
                # 只保留物理磁盘和主要挂载点
                if filesystem.startswith('/dev/') or mounted_on in ['/', '/home', '/var', '/tmp']:
                    disks.append({
                        "filesystem": filesystem,
                        "size": size,
                        "used": used,
                        "available": available,
                        "use_percent": use_percent,
                        "mounted_on": mounted_on
                    })
        
        return disks
    
    def get_basic_info(self, ssh_client: SSHClient) -> SkillResult:
        """
        获取基础系统信息
        
        Args:
            ssh_client: SSH客户端
            
        Returns:
            SkillResult: 系统信息
        """
        info = SystemInfoData()
        
        # 主机名
        result = ssh_client.execute_command("hostname")
        if result.is_success():
            info.hostname = result.data.get("stdout", "").strip()
        
        # OS信息
        result = ssh_client.execute_command("cat /etc/os-release | head -5")
        if result.is_success():
            os_lines = result.data.get("stdout", "").strip().split('\n')
            os_info = []
            for line in os_lines:
                if 'PRETTY_NAME' in line:
                    match = re.search(r'PRETTY_NAME="(.+)"', line)
                    if match:
                        os_info.append(match.group(1))
                elif 'VERSION_ID' in line:
                    match = re.search(r'VERSION_ID="(.+)"', line)
                    if match:
                        os_info.append(f"Version: {match.group(1)}")
            info.os_info = " ".join(os_info) if os_info else "Unknown"
        
        # 内核版本
        result = ssh_client.execute_command("uname -r")
        if result.is_success():
            info.kernel_version = result.data.get("stdout", "").strip()
        
        # 系统时间和运行时间
        result = ssh_client.execute_command("uptime")
        if result.is_success():
            uptime_data = self._parse_uptime(result.data.get("stdout", ""))
            info.uptime = uptime_data["uptime_str"]
            info.load_average = uptime_data["load_average"]
        
        result = ssh_client.execute_command("date")
        if result.is_success():
            info.current_time = result.data.get("stdout", "").strip()
        
        result = ssh_client.execute_command("date +%Z")
        if result.is_success():
            info.timezone = result.data.get("stdout", "").strip()
        
        return SkillResult(
            skill_name=self.name,
            status=SkillStatus.SUCCESS,
            data=info.to_dict(),
            message=f"系统信息收集完成: {info.hostname}"
        )
    
    def get_hardware_info(self, ssh_client: SSHClient) -> SkillResult:
        """
        获取硬件信息
        
        Args:
            ssh_client: SSH客户端
            
        Returns:
            SkillResult: 硬件信息
        """
        info = {
            "cpu": {},
            "memory": {},
            "disk": []
        }
        
        # CPU信息
        result = ssh_client.execute_command(r"lscpu | grep -E 'Model name|CPU\(s\)|Thread|Core|Socket|MHz'")
        if result.is_success():
            cpu_info = {}
            for line in result.data.get("stdout", "").split('\n'):
                if ':' in line:
                    key, value = line.split(':', 1)
                    cpu_info[key.strip()] = value.strip()
            info["cpu"] = cpu_info
        
        # 内存信息
        result = ssh_client.execute_command("free -m")
        if result.is_success():
            mem_lines = result.data.get("stdout", "").split('\n')
            for line in mem_lines:
                if line.startswith('Mem:'):
                    parts = line.split()
                    if len(parts) >= 4:
                        info["memory"] = {
                            "total_mb": int(parts[1]),
                            "used_mb": int(parts[2]),
                            "free_mb": int(parts[3]),
                            "total_gb": round(int(parts[1]) / 1024, 2)
                        }
        
        # 磁盘信息
        result = ssh_client.execute_command("df -h")
        if result.is_success():
            info["disk"] = self._parse_disk_info(result.data.get("stdout", ""))
        
        return SkillResult(
            skill_name=self.name,
            status=SkillStatus.SUCCESS,
            data=info,
            message=f"硬件信息: {info['memory'].get('total_gb', 'N/A')} GB 内存"
        )
    
    def get_running_services(self, ssh_client: SSHClient) -> SkillResult:
        """
        获取运行中的服务
        
        Args:
            ssh_client: SSH客户端
            
        Returns:
            SkillResult: 服务列表
        """
        # 尝试systemctl
        cmd = "systemctl list-units --type=service --state=running --no-pager --no-legend 2>/dev/null | head -30"
        result = ssh_client.execute_command(cmd)
        
        services = []
        if result.is_success():
            for line in result.data.get("stdout", "").split('\n'):
                parts = line.split()
                if len(parts) >= 4:
                    services.append({
                        "name": parts[0],
                        "load": parts[1],
                        "active": parts[2],
                        "sub": parts[3],
                        "description": " ".join(parts[4:]) if len(parts) > 4 else ""
                    })
        
        return SkillResult(
            skill_name=self.name,
            status=SkillStatus.SUCCESS,
            data={
                "services": services,
                "count": len(services)
            },
            message=f"发现 {len(services)} 个运行中的服务"
        )
    
    def get_network_info(self, ssh_client: SSHClient) -> SkillResult:
        """
        获取网络信息
        
        Args:
            ssh_client: SSH客户端
            
        Returns:
            SkillResult: 网络信息
        """
        # IP地址
        result = ssh_client.execute_command("ip addr show | grep 'inet ' | head -5")
        ip_info = result.data.get("stdout", "") if result.is_success() else ""
        
        # 网络连接
        result = ssh_client.execute_command("ss -tuln | wc -l")
        listening_ports = 0
        if result.is_success():
            try:
                listening_ports = int(result.data.get("stdout", "0").strip())
            except:
                pass
        
        # 活跃连接
        result = ssh_client.execute_command("ss -tun | grep ESTAB | wc -l")
        active_connections = 0
        if result.is_success():
            try:
                active_connections = int(result.data.get("stdout", "0").strip())
            except:
                pass
        
        return SkillResult(
            skill_name=self.name,
            status=SkillStatus.SUCCESS,
            data={
                "ip_info": ip_info.strip(),
                "listening_ports": listening_ports - 1,  # 减去标题行
                "active_connections": active_connections
            },
            message=f"网络: {active_connections} 个活跃连接"
        )
    
    def check_resource_limits(self, ssh_client: SSHClient) -> SkillResult:
        """
        检查资源限制
        
        Args:
            ssh_client: SSH客户端
            
        Returns:
            SkillResult: 资源限制信息
        """
        # 文件描述符限制
        result = ssh_client.execute_command("ulimit -n")
        fd_limit = result.data.get("stdout", "unknown").strip() if result.is_success() else "unknown"
        
        # 当前打开的文件
        result = ssh_client.execute_command("lsof 2>/dev/null | wc -l")
        open_files = 0
        if result.is_success():
            try:
                open_files = int(result.data.get("stdout", "0").strip())
            except:
                pass
        
        # 进程数限制
        result = ssh_client.execute_command("ulimit -u")
        proc_limit = result.data.get("stdout", "unknown").strip() if result.is_success() else "unknown"
        
        # 当前进程数
        result = ssh_client.execute_command("ps aux | wc -l")
        current_procs = 0
        if result.is_success():
            try:
                current_procs = int(result.data.get("stdout", "0").strip()) - 1
            except:
                pass
        
        return SkillResult(
            skill_name=self.name,
            status=SkillStatus.SUCCESS,
            data={
                "file_descriptor_limit": fd_limit,
                "open_files": open_files,
                "process_limit": proc_limit,
                "current_processes": current_procs
            },
            message=f"资源限制: FD={fd_limit}, 进程={current_procs}/{proc_limit}"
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
        
        action = kwargs.get("action", "basic")
        
        if action == "basic":
            return self.get_basic_info(ssh_client)
        
        elif action == "hardware":
            return self.get_hardware_info(ssh_client)
        
        elif action == "services":
            return self.get_running_services(ssh_client)
        
        elif action == "network":
            return self.get_network_info(ssh_client)
        
        elif action == "limits":
            return self.check_resource_limits(ssh_client)
        
        else:
            return self.format_error_result(f"未知操作: {action}")
