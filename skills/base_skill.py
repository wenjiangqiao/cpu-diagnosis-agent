"""
Skill基类 - 所有诊断技能的抽象基类
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
from dataclasses import dataclass
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class SkillStatus(Enum):
    """Skill执行状态"""
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    PARTIAL = "partial"


@dataclass
class SkillResult:
    """Skill执行结果"""
    skill_name: str
    status: SkillStatus
    data: Dict[str, Any]
    message: str = ""
    error: Optional[str] = None
    execution_time: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "skill_name": self.skill_name,
            "status": self.status.value,
            "data": self.data,
            "message": self.message,
            "error": self.error,
            "execution_time": self.execution_time,
        }
    
    def is_success(self) -> bool:
        """检查是否成功"""
        return self.status == SkillStatus.SUCCESS
    
    def is_failed(self) -> bool:
        """检查是否失败"""
        return self.status == SkillStatus.FAILED


class BaseSkill(ABC):
    """
    诊断技能基类
    
    所有具体的诊断技能都应继承此类，并实现execute方法。
    """
    
    def __init__(self, name: str, description: str = ""):
        self.name = name
        self.description = description
        self.logger = logging.getLogger(f"{__name__}.{name}")
    
    @abstractmethod
    def execute(self, **kwargs) -> SkillResult:
        """
        执行Skill的核心方法
        
        Args:
            **kwargs: 执行参数
            
        Returns:
            SkillResult: 执行结果
        """
        pass
    
    def validate_params(self, required_params: list, provided_params: dict) -> bool:
        """
        验证必需参数
        
        Args:
            required_params: 必需参数列表
            provided_params: 提供的参数字典
            
        Returns:
            bool: 是否验证通过
        """
        missing = [p for p in required_params if p not in provided_params]
        if missing:
            self.logger.error(f"缺少必需参数: {missing}")
            return False
        return True
    
    def format_error_result(self, error_msg: str) -> SkillResult:
        """
        格式化错误结果
        
        Args:
            error_msg: 错误信息
            
        Returns:
            SkillResult: 错误结果
        """
        return SkillResult(
            skill_name=self.name,
            status=SkillStatus.FAILED,
            data={},
            error=error_msg,
            message=f"Skill执行失败: {error_msg}"
        )
    
    def __str__(self) -> str:
        return f"{self.name}: {self.description}"
    
    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}(name='{self.name}')>"
