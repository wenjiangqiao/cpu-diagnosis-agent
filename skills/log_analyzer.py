"""
日志分析Skill - 分析系统日志中与CPU相关的异常
"""

import re
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta

from .base_skill import BaseSkill, SkillResult, SkillStatus
from .ssh_client import SSHClient


@dataclass
class LogEntry:
    """日志条目"""
    timestamp: str
    level: str  # ERROR, WARNING, INFO, etc.
    source: str  # 日志来源
    message: str
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class LogAnalyzer(BaseSkill):
    """
    日志分析Skill
    
    分析系统日志、dmesg、应用日志等，识别CPU相关异常。
    """
    
    # CPU相关错误模式
    CPU_ERROR_PATTERNS = [
        (r'thermal', 'CPU温度过高'),
        (r'throttl', 'CPU降频'),
        (r'overheat', '过热警告'),
        (r'CPU.*error', 'CPU硬件错误'),
        (r'MCE', '机器检查异常'),
        (r'watchdog', '看门狗超时'),
        (r' softlockup', '软锁死'),
        (r'hardlockup', '硬锁死'),
        (r'rcu_sched', 'RCU调度 stall'),
        (r'CPU.*stuck', 'CPU卡死'),
    ]
    
    # OOM相关模式
    OOM_PATTERNS = [
        (r'Out of memory', '内存不足'),
        (r'OOM', 'OOM killer触发'),
        (r'killed process', '进程被OOM killer终止'),
    ]
    
    def __init__(self):
        super().__init__(
            name="LogAnalyzer",
            description="系统日志分析和异常检测"
        )
    
    def _parse_syslog(self, stdout: str, max_entries: int = 100) -> List[LogEntry]:
        """解析syslog输出"""
        entries = []
        lines = stdout.strip().split('\n')
        
        for line in lines[-max_entries:]:  # 只取最后N条
            if not line.strip():
                continue
            
            # 尝试匹配常见的syslog格式
            # 格式: Mon Jan 1 12:00:00 hostname process[pid]: message
            match = re.match(
                r'^(\w{3}\s+\w{3}\s+\d+\s+\d{2}:\d{2}:\d{2})\s+(\S+)\s+(.*)$',
                line
            )
            
            if match:
                timestamp = match.group(1)
                source = match.group(2)
                message = match.group(3)
                
                # 判断日志级别
                level = "INFO"
                if 'error' in message.lower():
                    level = "ERROR"
                elif 'warn' in message.lower():
                    level = "WARNING"
                
                entries.append(LogEntry(
                    timestamp=timestamp,
                    level=level,
                    source=source,
                    message=message
                ))
            else:
                # 简化处理
                entries.append(LogEntry(
                    timestamp="",
                    level="UNKNOWN",
                    source="syslog",
                    message=line
                ))
        
        return entries
    
    def _match_patterns(self, text: str, patterns: List[tuple]) -> List[Dict]:
        """匹配模式并返回匹配结果"""
        matches = []
        for pattern, description in patterns:
            if re.search(pattern, text, re.IGNORECASE):
                matches.append({
                    "pattern": pattern,
                    "description": description,
                    "matched_text": text[:200]  # 限制长度
                })
        return matches
    
    def analyze_dmesg(self, ssh_client: SSHClient, lines: int = 200) -> SkillResult:
        """
        分析dmesg日志
        
        Args:
            ssh_client: SSH客户端
            lines: 分析行数
            
        Returns:
            SkillResult: 分析结果
        """
        cmd = f"dmesg | tail -{lines}"
        result = ssh_client.execute_command(cmd)
        
        if result.is_failed():
            return result
        
        dmesg_output = result.data.get("stdout", "")
        
        # 分析CPU相关错误
        cpu_errors = []
        oom_events = []
        
        for line in dmesg_output.split('\n'):
            # 检查CPU错误
            matches = self._match_patterns(line, self.CPU_ERROR_PATTERNS)
            if matches:
                cpu_errors.append({
                    "line": line,
                    "matches": matches
                })
            
            # 检查OOM事件
            matches = self._match_patterns(line, self.OOM_PATTERNS)
            if matches:
                oom_events.append({
                    "line": line,
                    "matches": matches
                })
        
        return SkillResult(
            skill_name=self.name,
            status=SkillStatus.SUCCESS,
            data={
                "cpu_errors": cpu_errors,
                "cpu_error_count": len(cpu_errors),
                "oom_events": oom_events,
                "oom_event_count": len(oom_events),
                "analyzed_lines": len(dmesg_output.split('\n')),
                "has_critical_errors": len(cpu_errors) > 0 or len(oom_events) > 0
            },
            message=f"dmesg分析完成: {len(cpu_errors)} 个CPU错误, {len(oom_events)} 个OOM事件"
        )
    
    def analyze_syslog(
        self, 
        ssh_client: SSHClient, 
        since: str = "1 hour ago",
        max_entries: int = 100
    ) -> SkillResult:
        """
        分析系统日志
        
        Args:
            ssh_client: SSH客户端
            since: 时间范围
            max_entries: 最大条目数
            
        Returns:
            SkillResult: 分析结果
        """
        # 使用journalctl如果可用，否则使用/var/log/syslog
        cmd = f"journalctl --since '{since}' --no-pager 2>/dev/null || tail -{max_entries} /var/log/syslog"
        result = ssh_client.execute_command(cmd)
        
        if result.is_failed():
            return result
        
        syslog_output = result.data.get("stdout", "")
        entries = self._parse_syslog(syslog_output, max_entries)
        
        # 分类统计
        errors = [e for e in entries if e.level == "ERROR"]
        warnings = [e for e in entries if e.level == "WARNING"]
        
        # 查找CPU相关日志
        cpu_related = []
        for entry in entries:
            if any(keyword in entry.message.lower() for keyword in 
                   ['cpu', 'processor', 'thermal', 'temperature', 'overheat']):
                cpu_related.append(entry.to_dict())
        
        return SkillResult(
            skill_name=self.name,
            status=SkillStatus.SUCCESS,
            data={
                "entries": [e.to_dict() for e in entries],
                "error_count": len(errors),
                "warning_count": len(warnings),
                "cpu_related_logs": cpu_related,
                "total_entries": len(entries)
            },
            message=f"系统日志分析完成: {len(entries)} 条记录, {len(errors)} 个错误"
        )
    
    def analyze_auth_log(self, ssh_client: SSHClient, lines: int = 100) -> SkillResult:
        """
        分析认证日志(检测暴力破解等)
        
        Args:
            ssh_client: SSH客户端
            lines: 分析行数
            
        Returns:
            SkillResult: 分析结果
        """
        cmd = f"tail -{lines} /var/log/auth.log 2>/dev/null || tail -{lines} /var/log/secure 2>/dev/null || echo 'No auth log found'"
        result = ssh_client.execute_command(cmd)
        
        if result.is_failed():
            return result
        
        auth_output = result.data.get("stdout", "")
        
        # 统计失败登录
        failed_logins = []
        for line in auth_output.split('\n'):
            if 'Failed password' in line or 'authentication failure' in line:
                failed_logins.append(line)
        
        # 统计IP
        ip_pattern = r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}'
        ip_counts = {}
        for line in failed_logins:
            ips = re.findall(ip_pattern, line)
            for ip in ips:
                ip_counts[ip] = ip_counts.get(ip, 0) + 1
        
        # 检测可疑IP
        suspicious_ips = {ip: count for ip, count in ip_counts.items() if count > 5}
        
        return SkillResult(
            skill_name=self.name,
            status=SkillStatus.SUCCESS,
            data={
                "failed_login_count": len(failed_logins),
                "suspicious_ips": suspicious_ips,
                "top_attackers": sorted(ip_counts.items(), key=lambda x: x[1], reverse=True)[:10],
                "has_brute_force": len(suspicious_ips) > 0
            },
            message=f"认证日志分析: {len(failed_logins)} 次失败登录, {len(suspicious_ips)} 个可疑IP"
        )
    
    def check_cron_jobs(self, ssh_client: SSHClient) -> SkillResult:
        """
        检查定时任务(可能的高CPU原因)
        
        Args:
            ssh_client: SSH客户端
            
        Returns:
            SkillResult: 定时任务信息
        """
        # 获取系统cron任务
        cmd = "cat /etc/crontab /etc/cron.d/* 2>/dev/null | grep -v '^#' | grep -v '^$'"
        result = ssh_client.execute_command(cmd)
        system_crons = result.data.get("stdout", "").strip() if result.is_success() else ""
        
        # 获取当前运行的cron
        cmd = "ps aux | grep cron | grep -v grep"
        result = ssh_client.execute_command(cmd)
        running_crons = result.data.get("stdout", "").strip() if result.is_success() else ""
        
        # 获取最近的cron日志
        cmd = "grep CRON /var/log/syslog 2>/dev/null | tail -20"
        result = ssh_client.execute_command(cmd)
        cron_logs = result.data.get("stdout", "").strip() if result.is_success() else ""
        
        # 解析cron条目
        cron_entries = []
        for line in system_crons.split('\n'):
            if line.strip() and not line.startswith('#'):
                parts = line.split(None, 5)
                if len(parts) >= 6:
                    cron_entries.append({
                        "schedule": " ".join(parts[:5]),
                        "command": parts[5]
                    })
        
        return SkillResult(
            skill_name=self.name,
            status=SkillStatus.SUCCESS,
            data={
                "system_cron_count": len(cron_entries),
                "cron_entries": cron_entries[:20],  # 限制返回数量
                "running_cron_processes": running_crons,
                "recent_cron_logs": cron_logs
            },
            message=f"发现 {len(cron_entries)} 个系统定时任务"
        )
    
    def get_recent_errors(
        self, 
        ssh_client: SSHClient, 
        hours: int = 1
    ) -> SkillResult:
        """
        获取最近的错误日志
        
        Args:
            ssh_client: SSH客户端
            hours: 时间范围(小时)
            
        Returns:
            SkillResult: 错误日志
        """
        since = f"{hours} hours ago"
        cmd = f"journalctl --priority=err --since '{since}' --no-pager 2>/dev/null || grep -i error /var/log/syslog | tail -50"
        result = ssh_client.execute_command(cmd)
        
        if result.is_failed():
            return result
        
        errors = result.data.get("stdout", "").strip().split('\n')
        errors = [e for e in errors if e.strip()]
        
        # 分类错误
        cpu_errors = [e for e in errors if any(kw in e.lower() for kw in ['cpu', 'processor'])]
        memory_errors = [e for e in errors if any(kw in e.lower() for kw in ['memory', 'oom', 'ram'])]
        io_errors = [e for e in errors if any(kw in e.lower() for kw in ['disk', 'io', 'filesystem'])]
        
        return SkillResult(
            skill_name=self.name,
            status=SkillStatus.SUCCESS,
            data={
                "total_errors": len(errors),
                "cpu_errors": cpu_errors[:20],
                "memory_errors": memory_errors[:20],
                "io_errors": io_errors[:20],
                "other_errors": [e for e in errors if e not in cpu_errors and e not in memory_errors and e not in io_errors][:20]
            },
            message=f"最近{hours}小时发现 {len(errors)} 个错误"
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
        
        action = kwargs.get("action", "dmesg")
        
        if action == "dmesg":
            return self.analyze_dmesg(
                ssh_client,
                lines=kwargs.get("lines", 200)
            )
        
        elif action == "syslog":
            return self.analyze_syslog(
                ssh_client,
                since=kwargs.get("since", "1 hour ago"),
                max_entries=kwargs.get("max_entries", 100)
            )
        
        elif action == "auth":
            return self.analyze_auth_log(
                ssh_client,
                lines=kwargs.get("lines", 100)
            )
        
        elif action == "cron":
            return self.check_cron_jobs(ssh_client)
        
        elif action == "errors":
            return self.get_recent_errors(
                ssh_client,
                hours=kwargs.get("hours", 1)
            )
        
        else:
            return self.format_error_result(f"未知操作: {action}")
