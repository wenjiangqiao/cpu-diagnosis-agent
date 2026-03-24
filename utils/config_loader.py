"""
配置加载器 - 加载和管理配置文件
"""

import os
import re
from typing import Any, Dict, Optional
from pathlib import Path


class ConfigLoader:
    """
    配置加载器
    
    支持YAML配置文件，支持环境变量替换。
    """
    
    def __init__(self, config_path: str = None):
        if config_path is None:
            # 默认配置文件路径
            config_path = Path(__file__).parent.parent / "config" / "config.yaml"
        
        self.config_path = Path(config_path)
        self._config: Dict[str, Any] = {}
        self._load()
    
    def _load(self):
        """加载配置文件"""
        try:
            import yaml
        except ImportError:
            raise ImportError("加载配置需要PyYAML: pip install pyyaml")
        
        if not self.config_path.exists():
            raise FileNotFoundError(f"配置文件不存在: {self.config_path}")
        
        with open(self.config_path, 'r', encoding='utf-8') as f:
            self._config = yaml.safe_load(f)
        
        # 替换环境变量
        self._config = self._replace_env_vars(self._config)
    
    def _replace_env_vars(self, obj: Any) -> Any:
        """递归替换环境变量"""
        if isinstance(obj, dict):
            return {k: self._replace_env_vars(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._replace_env_vars(item) for item in obj]
        elif isinstance(obj, str):
            # 支持 ${VAR} 和 ${VAR:default} 格式
            pattern = r'\$\{(\w+)(?::([^}]*))?\}'
            
            def replace_var(match):
                var_name = match.group(1)
                default_val = match.group(2)
                value = os.getenv(var_name, default_val)
                return value if value is not None else match.group(0)
            
            return re.sub(pattern, replace_var, obj)
        else:
            return obj
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置项
        
        Args:
            key: 配置键，支持点号分隔 (如 'ai.provider')
            default: 默认值
            
        Returns:
            Any: 配置值
        """
        keys = key.split('.')
        value = self._config
        
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        
        return value
    
    def get_ai_config(self) -> Dict[str, Any]:
        """获取AI配置"""
        return self.get('ai', {})
    
    def get_servers_config(self) -> Dict[str, Any]:
        """获取服务器配置"""
        return self.get('servers', {})
    
    def get_diagnosis_config(self) -> Dict[str, Any]:
        """获取诊断配置"""
        return self.get('diagnosis', {})
    
    def get_logging_config(self) -> Dict[str, Any]:
        """获取日志配置"""
        return self.get('logging', {})
    
    def get_report_config(self) -> Dict[str, Any]:
        """获取报告配置"""
        return self.get('report', {})
    
    @property
    def config(self) -> Dict[str, Any]:
        """获取完整配置"""
        return self._config
