"""
AI诊断器 - 调用AI API进行根因分析和建议生成
"""

import json
import os
import time
from typing import Dict, Any, Optional, List
from dataclasses import dataclass

from utils.config_loader import ConfigLoader
from utils.logger import setup_logger


# 硬编码的API默认配置
# ⚠️ 安全提醒：不要在此写入真实API密钥！请通过环境变量 AI_API_KEY 设置
DEFAULT_API_KEY = os.getenv("AI_API_KEY", "")
DEFAULT_BASE_URL = "https://api.siliconflow.cn/v1"
DEFAULT_MODEL = "THUDM/GLM-4-9B-0414"  # 默认使用 GLM-4-9B-0414 模型


@dataclass
class DiagnosisRequest:
    """诊断请求数据"""
    hostname: str
    system_info: Dict[str, Any]
    cpu_data: Dict[str, Any]
    process_data: Dict[str, Any]
    log_data: Dict[str, Any]
    user_question: str = ""


class AIDiagnoser:
    """
    AI诊断器
    
    使用大语言模型分析诊断数据，生成根因分析和修复建议。
    支持OpenAI、Kimi、Azure等多种AI服务。
    """
    
    SYSTEM_PROMPT = """你是一位资深Linux系统运维专家和性能调优工程师。
你的任务是根据收集到的服务器CPU诊断数据，进行深度分析并给出专业的根因诊断和修复建议。

请按以下结构进行分析：

## 1. 问题总结
简要总结当前CPU状况和主要异常点。

## 2. 根因分析
- 列出可能的根因（按概率排序）
- 每个根因给出判断依据
- 说明该根因对系统的影响

## 3. 详细分析
- CPU使用率趋势分析
- 高CPU进程分析
- 系统负载分析
- 异常日志关联分析

## 4. 修复建议
针对每个可能的根因，给出具体的修复步骤：
- 立即缓解措施（可马上执行）
- 长期优化方案
- 预防措施

## 5. 监控建议
建议设置哪些监控指标和告警阈值。

请使用中文回答，保持专业、准确、可操作。"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化AI诊断器
        
        Args:
            config: AI配置，如果不提供则使用硬编码默认值
        """
        if config is None:
            config = {}
        
        self.config = config
        self.provider = config.get('provider', 'siliconflow')
        # 优先使用硬编码的API密钥，其次从配置中获取
        self.api_key = DEFAULT_API_KEY or config.get('api_key')
        self.base_url = config.get('base_url') or DEFAULT_BASE_URL
        self.model = config.get('model') or DEFAULT_MODEL
        self.temperature = config.get('temperature', 0.3)
        self.max_tokens = config.get('max_tokens', 4096)
        
        self.logger = setup_logger("ai_diagnoser")
        
        if not self.api_key:
            self.logger.warning("未配置API密钥，AI诊断功能将不可用。请在 ai_diagnoser.py 中设置 DEFAULT_API_KEY")
    
    def _build_prompt(self, request: DiagnosisRequest) -> str:
        """
        构建诊断提示词
        
        Args:
            request: 诊断请求数据
            
        Returns:
            str: 完整的提示词
        """
        prompt = f"""请分析以下服务器CPU诊断数据：

## 服务器信息
- 主机名: {request.hostname}
- 用户问题: {request.user_question if request.user_question else '无特定问题，进行全面诊断'}

## 系统信息
```json
{json.dumps(request.system_info, indent=2, ensure_ascii=False)}
```

## CPU数据
```json
{json.dumps(request.cpu_data, indent=2, ensure_ascii=False)}
```

## 进程数据
```json
{json.dumps(request.process_data, indent=2, ensure_ascii=False)}
```

## 日志数据
```json
{json.dumps(request.log_data, indent=2, ensure_ascii=False)}
```

请基于以上数据进行专业的根因分析和给出修复建议。
"""
        return prompt
    
    def _call_openai_api(self, messages: List[Dict[str, str]]) -> Optional[str]:
        """
        调用OpenAI兼容API
        
        Args:
            messages: 消息列表
            
        Returns:
            Optional[str]: AI回复内容
        """
        try:
            from openai import OpenAI
        except ImportError:
            self.logger.error("使用AI诊断需要安装openai: pip install openai")
            return None
        
        try:
            client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url
            )
            
            response = client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            self.logger.error(f"API调用失败: {str(e)}")
            return None
    
    def diagnose(self, request: DiagnosisRequest) -> Dict[str, Any]:
        """
        执行AI诊断
        
        Args:
            request: 诊断请求
            
        Returns:
            Dict[str, Any]: 诊断结果
        """
        if not self.api_key:
            return {
                "success": False,
                "error": "未配置API密钥",
                "analysis": "请在配置文件中设置AI API密钥，或通过环境变量 AI_API_KEY 设置。"
            }
        
        self.logger.info(f"开始对 {request.hostname} 进行AI诊断")
        start_time = time.time()
        
        # 构建消息
        messages = [
            {"role": "system", "content": self.SYSTEM_PROMPT},
            {"role": "user", "content": self._build_prompt(request)}
        ]
        
        # 调用API
        analysis = self._call_openai_api(messages)
        
        execution_time = time.time() - start_time
        
        if analysis:
            self.logger.info(f"AI诊断完成，耗时 {execution_time:.2f} 秒")
            return {
                "success": True,
                "analysis": analysis,
                "execution_time": execution_time,
                "model": self.model,
                "provider": self.provider
            }
        else:
            self.logger.error("AI诊断失败")
            return {
                "success": False,
                "error": "API调用失败",
                "analysis": "AI分析失败，请检查API配置和网络连接。",
                "execution_time": execution_time
            }
    
    def diagnose_simple(
        self,
        hostname: str,
        system_info: Dict[str, Any],
        cpu_data: Dict[str, Any],
        process_data: Dict[str, Any],
        log_data: Dict[str, Any],
        user_question: str = ""
    ) -> str:
        """
        简化的诊断接口
        
        Args:
            hostname: 主机名
            system_info: 系统信息
            cpu_data: CPU数据
            process_data: 进程数据
            log_data: 日志数据
            user_question: 用户问题
            
        Returns:
            str: AI分析结果
        """
        request = DiagnosisRequest(
            hostname=hostname,
            system_info=system_info,
            cpu_data=cpu_data,
            process_data=process_data,
            log_data=log_data,
            user_question=user_question
        )
        
        result = self.diagnose(request)
        return result.get("analysis", "诊断失败")
    
    def quick_diagnose(self, cpu_percent: float, load_avg: float) -> str:
        """
        快速诊断 - 基于简单指标给出初步判断
        
        Args:
            cpu_percent: CPU使用率
            load_avg: 平均负载
            
        Returns:
            str: 初步判断
        """
        if cpu_percent < 50 and load_avg < 2:
            return "系统负载正常，CPU使用率适中。"
        elif cpu_percent > 90:
            return "CPU使用率极高，可能存在CPU密集型进程或系统异常。"
        elif load_avg > cpu_percent / 100 * 4:
            return "系统负载相对于CPU使用率偏高，可能存在IO等待或大量进程竞争。"
        else:
            return "系统有一定负载，建议进一步分析具体进程。"


class MockDiagnoser:
    """
    模拟诊断器 - 用于测试或无API密钥时的回退方案
    """
    
    def diagnose(self, request: DiagnosisRequest) -> Dict[str, Any]:
        """模拟诊断"""
        analysis = f"""## 模拟诊断报告

**注意**: 当前未配置AI API密钥，以下是基于规则的模拟分析。

### 1. 问题总结
服务器 {request.hostname} 的CPU诊断已完成。

### 2. 根因分析
- 请配置AI API密钥以获取智能分析
- 当前仅提供基础数据汇总

### 3. 修复建议
1. 在 config/config.yaml 中配置AI参数
2. 或通过环境变量设置: export AI_API_KEY=your_key

### 4. 支持的AI服务
- Kimi (Moonshot)
- OpenAI
- Azure OpenAI
- Ollama (本地模型)
"""
        return {
            "success": True,
            "analysis": analysis,
            "is_mock": True
        }
    
    def diagnose_simple(self, **kwargs) -> str:
        """简化诊断"""
        return self.diagnose(DiagnosisRequest(**kwargs)).get("analysis", "")
    
    def quick_diagnose(self, cpu_percent: float, load_avg: float) -> str:
        """快速诊断"""
        if cpu_percent < 50:
            return "CPU使用率正常"
        elif cpu_percent < 80:
            return "CPU使用率偏高，建议关注"
        else:
            return "CPU使用率很高，需要立即关注"


def create_diagnoser(config: Optional[Dict[str, Any]] = None) -> AIDiagnoser:
    """
    创建诊断器工厂函数
    
    Args:
        config: AI配置
        
    Returns:
        AIDiagnoser: 诊断器实例
    """
    if config is None:
        config = ConfigLoader().get_ai_config()
    
    # 优先使用硬编码的API密钥，其次从配置文件中获取
    api_key = DEFAULT_API_KEY or config.get('api_key')
    
    if not api_key or api_key.startswith('${'):
        # 没有有效API密钥，返回模拟诊断器
        return MockDiagnoser()
    
    # 合并配置：硬编码默认值 + 配置文件
    merged_config = {
        'provider': config.get('provider', 'siliconflow'),
        'api_key': api_key,
        'base_url': config.get('base_url') or DEFAULT_BASE_URL,
        'model': config.get('model') or DEFAULT_MODEL,
        'temperature': config.get('temperature', 0.3),
        'max_tokens': config.get('max_tokens', 4096),
    }
    
    return AIDiagnoser(merged_config)
