"""
SSH客户端Skill - 用于连接远程服务器并执行命令
"""

import time
import socket
from typing import Optional, List, Tuple
from dataclasses import dataclass

try:
    import paramiko
except ImportError:
    paramiko = None

from .base_skill import BaseSkill, SkillResult, SkillStatus


@dataclass
class SSHConfig:
    """SSH连接配置"""
    hostname: str
    port: int = 22
    username: str = "root"
    password: Optional[str] = None
    private_key: Optional[str] = None
    private_key_passphrase: Optional[str] = None
    timeout: int = 30
    
    def to_paramiko_kwargs(self) -> dict:
        """转换为paramiko连接参数"""
        kwargs = {
            "hostname": self.hostname,
            "port": self.port,
            "username": self.username,
            "timeout": self.timeout,
            "allow_agent": False,
            "look_for_keys": False,
        }
        if self.password:
            kwargs["password"] = self.password
        if self.private_key:
            kwargs["key_filename"] = self.private_key
        return kwargs


class SSHClient(BaseSkill):
    """
    SSH客户端Skill
    
    提供SSH连接管理和远程命令执行能力。
    """
    
    def __init__(self):
        super().__init__(
            name="SSHClient",
            description="SSH连接管理和远程命令执行"
        )
        self._client: Optional[paramiko.SSHClient] = None
        self._config: Optional[SSHConfig] = None
        self._connected = False
        
        if paramiko is None:
            raise ImportError(
                "使用SSHClient需要安装paramiko: pip install paramiko"
            )
    
    def connect(self, config: SSHConfig) -> SkillResult:
        """
        建立SSH连接
        
        Args:
            config: SSH连接配置
            
        Returns:
            SkillResult: 连接结果
        """
        start_time = time.time()
        
        try:
            self._client = paramiko.SSHClient()
            self._client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            self._client.connect(**config.to_paramiko_kwargs())
            
            self._config = config
            self._connected = True
            
            self.logger.info(f"成功连接到 {config.hostname}:{config.port}")
            
            return SkillResult(
                skill_name=self.name,
                status=SkillStatus.SUCCESS,
                data={
                    "hostname": config.hostname,
                    "port": config.port,
                    "username": config.username,
                    "connected": True
                },
                message=f"成功连接到 {config.hostname}:{config.port}",
                execution_time=time.time() - start_time
            )
            
        except paramiko.AuthenticationException as e:
            error_msg = f"SSH认证失败: {str(e)}"
            self.logger.error(error_msg)
            return self.format_error_result(error_msg)
        except socket.timeout as e:
            error_msg = f"SSH连接超时: {str(e)}"
            self.logger.error(error_msg)
            return self.format_error_result(error_msg)
        except Exception as e:
            error_msg = f"SSH连接失败: {str(e)}"
            self.logger.error(error_msg)
            return self.format_error_result(error_msg)
    
    def execute_command(
        self, 
        command: str, 
        timeout: int = 60,
        sudo: bool = False
    ) -> SkillResult:
        """
        在远程服务器执行命令
        
        Args:
            command: 要执行的命令
            timeout: 命令执行超时(秒)
            sudo: 是否使用sudo
            
        Returns:
            SkillResult: 执行结果
        """
        if not self._connected or self._client is None:
            return self.format_error_result("SSH未连接")
        
        start_time = time.time()
        
        try:
            if sudo and self._config and self._config.password:
                # 使用sudo执行
                command = f"echo '{self._config.password}' | sudo -S {command}"
            
            self.logger.debug(f"执行命令: {command}")
            
            stdin, stdout, stderr = self._client.exec_command(command, timeout=timeout)
            
            exit_code = stdout.channel.recv_exit_status()
            stdout_data = stdout.read().decode('utf-8', errors='ignore').strip()
            stderr_data = stderr.read().decode('utf-8', errors='ignore').strip()
            
            execution_time = time.time() - start_time
            
            # 检查是否有错误
            if exit_code != 0:
                status = SkillStatus.FAILED
                message = f"命令执行失败 (exit code: {exit_code})"
            else:
                status = SkillStatus.SUCCESS
                message = "命令执行成功"
            
            return SkillResult(
                skill_name=self.name,
                status=status,
                data={
                    "command": command,
                    "exit_code": exit_code,
                    "stdout": stdout_data,
                    "stderr": stderr_data,
                    "hostname": self._config.hostname if self._config else None
                },
                message=message,
                execution_time=execution_time
            )
            
        except Exception as e:
            error_msg = f"命令执行异常: {str(e)}"
            self.logger.error(error_msg)
            return self.format_error_result(error_msg)
    
    def execute_commands(
        self, 
        commands: List[str], 
        timeout: int = 60,
        stop_on_error: bool = True
    ) -> SkillResult:
        """
        批量执行多个命令
        
        Args:
            commands: 命令列表
            timeout: 每个命令的超时(秒)
            stop_on_error: 遇到错误时是否停止
            
        Returns:
            SkillResult: 批量执行结果
        """
        if not self._connected:
            return self.format_error_result("SSH未连接")
        
        start_time = time.time()
        results = []
        has_error = False
        
        for cmd in commands:
            result = self.execute_command(cmd, timeout=timeout)
            results.append(result.to_dict())
            
            if result.is_failed():
                has_error = True
                if stop_on_error:
                    break
        
        status = SkillStatus.PARTIAL if has_error else SkillStatus.SUCCESS
        
        return SkillResult(
            skill_name=self.name,
            status=status,
            data={
                "commands": commands,
                "results": results,
                "total": len(commands),
                "success": sum(1 for r in results if r["status"] == "success"),
                "failed": sum(1 for r in results if r["status"] == "failed")
            },
            message=f"批量执行完成: {len(results)}/{len(commands)}",
            execution_time=time.time() - start_time
        )
    
    def disconnect(self) -> None:
        """关闭SSH连接"""
        if self._client:
            self._client.close()
            self._connected = False
            self.logger.info("SSH连接已关闭")
    
    def is_connected(self) -> bool:
        """检查连接状态"""
        return self._connected and self._client is not None
    
    def execute(self, **kwargs) -> SkillResult:
        """
        Skill统一执行接口
        
        Args:
            action: 操作类型 (connect, execute, disconnect)
            **kwargs: 其他参数
            
        Returns:
            SkillResult: 执行结果
        """
        action = kwargs.get("action", "execute")
        
        if action == "connect":
            config = kwargs.get("config")
            if isinstance(config, dict):
                config = SSHConfig(**config)
            return self.connect(config)
        
        elif action == "execute":
            command = kwargs.get("command")
            if not command:
                return self.format_error_result("缺少command参数")
            return self.execute_command(
                command,
                timeout=kwargs.get("timeout", 60),
                sudo=kwargs.get("sudo", False)
            )
        
        elif action == "execute_batch":
            commands = kwargs.get("commands", [])
            return self.execute_commands(
                commands,
                timeout=kwargs.get("timeout", 60),
                stop_on_error=kwargs.get("stop_on_error", True)
            )
        
        elif action == "disconnect":
            self.disconnect()
            return SkillResult(
                skill_name=self.name,
                status=SkillStatus.SUCCESS,
                data={"connected": False},
                message="连接已断开"
            )
        
        else:
            return self.format_error_result(f"未知操作: {action}")
    
    def __enter__(self):
        """上下文管理器入口"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.disconnect()
        return False
