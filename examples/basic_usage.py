"""
基础使用示例 - 演示如何使用CPU诊断Agent的API
"""

import sys
from pathlib import Path

# 添加父目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from skills import SSHClient, SSHConfig, CPUCollector, ProcessAnalyzer
from ai_diagnoser import create_diagnoser, DiagnosisRequest


def diagnose_server(hostname: str, username: str, password: str):
    """
    诊断服务器CPU
    
    Args:
        hostname: 服务器地址
        username: 用户名
        password: 密码
    """
    # 创建SSH配置
    ssh_config = SSHConfig(
        hostname=hostname,
        port=22,
        username=username,
        password=password
    )
    
    # 创建SSH客户端并连接
    ssh_client = SSHClient()
    result = ssh_client.connect(ssh_config)
    
    if result.is_failed():
        print(f"连接失败: {result.error}")
        return
    
    try:
        print(f"✅ 已连接到 {hostname}")
        
        # 1. 收集CPU数据
        print("\n📊 收集CPU数据...")
        cpu_collector = CPUCollector()
        
        result = cpu_collector.execute(
            action="collect_once",
            ssh_client=ssh_client
        )
        
        if result.is_success():
            cpu_data = result.data
            print(f"   CPU使用率: {cpu_data.get('usage_percent', 'N/A')}%")
            print(f"   负载: {cpu_data.get('load_avg_1m', 'N/A')}")
        
        # 2. 分析进程
        print("\n🔍 分析进程...")
        process_analyzer = ProcessAnalyzer()
        
        result = process_analyzer.execute(
            action="high_cpu",
            ssh_client=ssh_client,
            threshold=5.0
        )
        
        if result.is_success():
            procs = result.data.get('processes', [])
            print(f"   发现 {len(procs)} 个高CPU进程")
            for proc in procs[:3]:  # 只显示前3个
                print(f"   - {proc['command'][:50]}: {proc['cpu_percent']}%")
        
        # 3. AI诊断 (如果配置了API密钥)
        print("\n🤖 AI诊断...")
        diagnoser = create_diagnoser()
        
        request = DiagnosisRequest(
            hostname=hostname,
            system_info={"hostname": hostname},
            cpu_data=cpu_data if 'cpu_data' in dir() else {},
            process_data=result.data if result.is_success() else {},
            log_data={}
        )
        
        diagnosis_result = diagnoser.diagnose(request)
        print(f"\n{diagnosis_result.get('analysis', '无分析结果')}")
        
    finally:
        ssh_client.disconnect()
        print(f"\n👋 已断开连接")


if __name__ == "__main__":
    # 示例: 诊断本地虚拟机
    # 请替换为实际的服务器信息
    
    HOST = "192.168.1.100"
    USER = "root"
    PASS = "your_password"
    
    print("=" * 60)
    print("CPU诊断Agent - 基础使用示例")
    print("=" * 60)
    
    # 注意: 使用前请确保配置了正确的服务器信息
    # diagnose_server(HOST, USER, PASS)
    
    print("\n提示: 编辑此文件，设置正确的HOST/USER/PASS后运行")
