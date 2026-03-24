"""
报告生成器 - 生成诊断报告
"""

import os
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List


class ReportGenerator:
    """
    诊断报告生成器
    
    支持生成Markdown、JSON、HTML格式的诊断报告。
    """
    
    def __init__(self, output_dir: str = "reports"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    def generate_markdown(
        self, 
        hostname: str,
        diagnosis_data: Dict[str, Any],
        ai_analysis: str
    ) -> str:
        """
        生成Markdown格式报告
        
        Args:
            hostname: 主机名
            diagnosis_data: 诊断数据
            ai_analysis: AI分析结果
            
        Returns:
            str: Markdown内容
        """
        md = f"""# CPU诊断报告

## 基本信息

| 项目 | 值 |
|------|------|
| 主机名 | {hostname} |
| 诊断时间 | {datetime.now().strftime("%Y-%m-%d %H:%M:%S")} |
| 报告ID | {self.timestamp} |

---

## AI诊断分析

{ai_analysis}

---

## 详细数据

### 系统信息

```json
{json.dumps(diagnosis_data.get('system_info', {}), indent=2, ensure_ascii=False)}
```

### CPU数据

```json
{json.dumps(diagnosis_data.get('cpu_data', {}), indent=2, ensure_ascii=False)}
```

### 进程分析

```json
{json.dumps(diagnosis_data.get('process_data', {}), indent=2, ensure_ascii=False)}
```

### 日志分析

```json
{json.dumps(diagnosis_data.get('log_data', {}), indent=2, ensure_ascii=False)}
```

---

*报告由智能服务器CPU诊断Agent自动生成*
"""
        return md
    
    def generate_json(
        self, 
        hostname: str,
        diagnosis_data: Dict[str, Any],
        ai_analysis: str
    ) -> str:
        """
        生成JSON格式报告
        
        Args:
            hostname: 主机名
            diagnosis_data: 诊断数据
            ai_analysis: AI分析结果
            
        Returns:
            str: JSON内容
        """
        report = {
            "report_info": {
                "hostname": hostname,
                "timestamp": datetime.now().isoformat(),
                "report_id": self.timestamp,
                "version": "1.0"
            },
            "ai_analysis": ai_analysis,
            "data": diagnosis_data
        }
        return json.dumps(report, indent=2, ensure_ascii=False)
    
    def generate_html(
        self, 
        hostname: str,
        diagnosis_data: Dict[str, Any],
        ai_analysis: str
    ) -> str:
        """
        生成HTML格式报告
        
        Args:
            hostname: 主机名
            diagnosis_data: 诊断数据
            ai_analysis: AI分析结果
            
        Returns:
            str: HTML内容
        """
        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>CPU诊断报告 - {hostname}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            line-height: 1.6;
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
            background-color: #f5f5f5;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 30px;
        }}
        .card {{
            background: white;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            margin-bottom: 20px;
        }}
        .ai-analysis {{
            background: #f0f9ff;
            border-left: 4px solid #3b82f6;
            padding: 20px;
            white-space: pre-wrap;
        }}
        pre {{
            background: #1e293b;
            color: #e2e8f0;
            padding: 15px;
            border-radius: 6px;
            overflow-x: auto;
        }}
        h1, h2, h3 {{
            margin-top: 0;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
        }}
        th, td {{
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #e2e8f0;
        }}
        th {{
            background-color: #f8fafc;
            font-weight: 600;
        }}
        .footer {{
            text-align: center;
            color: #64748b;
            margin-top: 40px;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1>🖥️ CPU诊断报告</h1>
        <p>主机: <strong>{hostname}</strong> | 时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
    </div>
    
    <div class="card">
        <h2>🤖 AI诊断分析</h2>
        <div class="ai-analysis">{ai_analysis}</div>
    </div>
    
    <div class="card">
        <h2>📊 详细数据</h2>
        <p>详细诊断数据请查看JSON报告或Markdown报告。</p>
    </div>
    
    <div class="footer">
        <p>报告由智能服务器CPU诊断Agent自动生成</p>
        <p>报告ID: {self.timestamp}</p>
    </div>
</body>
</html>"""
        return html
    
    def save_report(
        self, 
        hostname: str,
        diagnosis_data: Dict[str, Any],
        ai_analysis: str,
        formats: List[str] = None
    ) -> Dict[str, str]:
        """
        保存报告到文件
        
        Args:
            hostname: 主机名
            diagnosis_data: 诊断数据
            ai_analysis: AI分析结果
            formats: 格式列表 (markdown, json, html)
            
        Returns:
            Dict[str, str]: 生成的文件路径
        """
        if formats is None:
            formats = ['markdown', 'json']
        
        safe_hostname = hostname.replace('/', '_').replace('\\', '_')
        files = {}
        
        if 'markdown' in formats:
            md_content = self.generate_markdown(hostname, diagnosis_data, ai_analysis)
            md_path = self.output_dir / f"cpu_diagnosis_{safe_hostname}_{self.timestamp}.md"
            with open(md_path, 'w', encoding='utf-8') as f:
                f.write(md_content)
            files['markdown'] = str(md_path)
        
        if 'json' in formats:
            json_content = self.generate_json(hostname, diagnosis_data, ai_analysis)
            json_path = self.output_dir / f"cpu_diagnosis_{safe_hostname}_{self.timestamp}.json"
            with open(json_path, 'w', encoding='utf-8') as f:
                f.write(json_content)
            files['json'] = str(json_path)
        
        if 'html' in formats:
            html_content = self.generate_html(hostname, diagnosis_data, ai_analysis)
            html_path = self.output_dir / f"cpu_diagnosis_{safe_hostname}_{self.timestamp}.html"
            with open(html_path, 'w', encoding='utf-8') as f:
                f.write(html_content)
            files['html'] = str(html_path)
        
        return files
