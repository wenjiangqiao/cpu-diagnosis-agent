"""
智能服务器CPU诊断Agent - 主程序入口

使用方法:
    python main.py --host <hostname> --user <username> [--password <password>]
    
示例:
    python main.py --host 192.168.1.100 --user root --password secret
    python main.py --host server.example.com --user admin --key-file ~/.ssh/id_rsa
"""

import os
import sys
import json
import argparse
import getpass
from pathlib import Path
from typing import Optional, Dict, Any

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from skills import (
    SSHClient, SSHConfig,
    CPUCollector, ProcessAnalyzer, 
    LogAnalyzer, SystemInfo
)
from ai_diagnoser import create_diagnoser, DiagnosisRequest
from utils.config_loader import ConfigLoader
from utils.logger import setup_logger
from utils.report_generator import ReportGenerator


def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        description='智能服务器CPU诊断Agent - 自动诊断远程服务器CPU异常',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
环境变量:
    AI_API_KEY          AI服务API密钥
    
配置文件:
    config/config.yaml  详细配置
        """
    )
    
    # 连接参数
    parser.add_argument('--host', '-H', required=True,
                        help='目标服务器主机名或IP地址')
    parser.add_argument('--port', '-p', type=int, default=22,
                        help='SSH端口 (默认: 22)')
    parser.add_argument('--user', '-u', default='root',
                        help='SSH用户名 (默认: root)')
    parser.add_argument('--password', '-P',
                        help='SSH密码 (如不提供会提示输入)')
    parser.add_argument('--key-file', '-k',
                        help='SSH私钥文件路径')
    parser.add_argument('--key-passphrase',
                        help='SSH私钥密码')
    
    # 诊断参数
    parser.add_argument('--samples', '-s', type=int, default=10,
                        help='CPU采样次数 (默认: 10)')
    parser.add_argument('--interval', '-i', type=int, default=2,
                        help='采样间隔秒数 (默认: 2)')
    parser.add_argument('--threshold', '-t', type=float, default=10.0,
                        help='高CPU进程阈值%% (默认: 10)')
    
    # 输出参数
    parser.add_argument('--output-dir', '-o', default='reports',
                        help='报告输出目录 (默认: reports)')
    parser.add_argument('--format', '-f', nargs='+', 
                        choices=['markdown', 'json', 'html', 'console'],
                        default=['markdown', 'console'],
                        help='输出格式 (默认: markdown console)')
    parser.add_argument('--no-report', action='store_true',
                        help='不生成报告文件，只在控制台输出')
    
    # 其他参数
    parser.add_argument('--question', '-q',
                        help='向AI询问的特定问题')
    parser.add_argument('--verbose', '-v', action='store_true',
                        help='详细输出')
    parser.add_argument('--quick', action='store_true',
                        help='快速模式，减少诊断项目')
    
    return parser.parse_args()


def get_ssh_config(args) -> SSHConfig:
    """根据参数创建SSH配置"""
    password = args.password
    if password is None and args.key_file is None:
        # 交互式输入密码
        password = getpass.getpass(f"输入 {args.user}@{args.host} 的密码: ")
    
    return SSHConfig(
        hostname=args.host,
        port=args.port,
        username=args.user,
        password=password,
        private_key=args.key_file,
        private_key_passphrase=args.key_passphrase,
        timeout=30
    )


def collect_diagnosis_data(
    ssh_client: SSHClient,
    args,
    logger
) -> Dict[str, Any]:
    """
    收集诊断数据
    
    Args:
        ssh_client: SSH客户端
        args: 命令行参数
        logger: 日志器
        
    Returns:
        Dict[str, Any]: 收集的数据
    """
    logger.info("开始收集诊断数据...")
    
    data = {
        "system_info": {},
        "cpu_data": {},
        "process_data": {},
        "log_data": {}
    }
    
    # 1. 系统信息
    logger.info("[1/4] 收集系统信息...")
    system_info_skill = SystemInfo()
    result = system_info_skill.execute(
        action="basic",
        ssh_client=ssh_client
    )
    if result.is_success():
        data["system_info"] = result.data
        hostname = result.data.get('hostname', args.host)
    else:
        hostname = args.host
        logger.warning(f"系统信息收集失败: {result.error}")
    
    # 2. CPU数据
    logger.info("[2/4] 收集CPU数据...")
    cpu_collector = CPUCollector()
    
    # 收集历史数据
    result = cpu_collector.execute(
        action="collect_history",
        ssh_client=ssh_client,
        samples=args.samples,
        interval=args.interval
    )
    if result.is_success():
        data["cpu_data"]["history"] = result.data
    else:
        logger.warning(f"CPU历史数据收集失败: {result.error}")
    
    # 收集高CPU进程
    result = cpu_collector.execute(
        action="top_processes",
        ssh_client=ssh_client,
        n=20
    )
    if result.is_success():
        data["cpu_data"]["top_processes"] = result.data
    
    # 3. 进程分析
    logger.info("[3/4] 分析进程...")
    process_analyzer = ProcessAnalyzer()
    
    result = process_analyzer.execute(
        action="high_cpu",
        ssh_client=ssh_client,
        threshold=args.threshold,
        limit=20
    )
    if result.is_success():
        data["process_data"]["high_cpu_processes"] = result.data
    
    # 检查僵尸进程
    result = process_analyzer.execute(
        action="zombies",
        ssh_client=ssh_client
    )
    if result.is_success():
        data["process_data"]["zombie_processes"] = result.data
    
    if not args.quick:
        # IO等待分析
        result = process_analyzer.execute(
            action="io_wait",
            ssh_client=ssh_client
        )
        if result.is_success():
            data["process_data"]["io_analysis"] = result.data
    
    # 4. 日志分析
    logger.info("[4/4] 分析日志...")
    log_analyzer = LogAnalyzer()
    
    result = log_analyzer.execute(
        action="dmesg",
        ssh_client=ssh_client,
        lines=200
    )
    if result.is_success():
        data["log_data"]["dmesg"] = result.data
    
    result = log_analyzer.execute(
        action="errors",
        ssh_client=ssh_client,
        hours=1
    )
    if result.is_success():
        data["log_data"]["recent_errors"] = result.data
    
    if not args.quick:
        # 认证日志分析
        result = log_analyzer.execute(
            action="auth",
            ssh_client=ssh_client,
            lines=100
        )
        if result.is_success():
            data["log_data"]["auth"] = result.data
    
    logger.info("数据收集完成")
    return data, hostname


def main():
    """主函数"""
    args = parse_args()
    
    # 设置日志
    log_level = "DEBUG" if args.verbose else "INFO"
    logger = setup_logger("cpu_diagnosis", log_level)
    
    logger.info("=" * 60)
    logger.info("智能服务器CPU诊断Agent 启动")
    logger.info("=" * 60)
    logger.info(f"目标服务器: {args.host}:{args.port}")
    logger.info(f"登录用户: {args.user}")
    
    # 创建SSH客户端并连接
    ssh_config = get_ssh_config(args)
    ssh_client = SSHClient()
    
    logger.info(f"正在连接 {args.host}...")
    result = ssh_client.connect(ssh_config)
    
    if result.is_failed():
        logger.error(f"连接失败: {result.error}")
        print(f"\n❌ 连接失败: {result.error}")
        sys.exit(1)
    
    logger.info("SSH连接成功")
    
    try:
        # 收集诊断数据
        diagnosis_data, hostname = collect_diagnosis_data(ssh_client, args, logger)
        
        # AI诊断
        logger.info("正在进行AI诊断分析...")
        diagnoser = create_diagnoser()
        
        ai_result = diagnoser.diagnose(DiagnosisRequest(
            hostname=hostname,
            system_info=diagnosis_data["system_info"],
            cpu_data=diagnosis_data["cpu_data"],
            process_data=diagnosis_data["process_data"],
            log_data=diagnosis_data["log_data"],
            user_question=args.question or ""
        ))
        
        analysis = ai_result.get("analysis", "诊断失败")
        
        # 控制台输出
        if 'console' in args.format:
            print("\n" + "=" * 80)
            print("                         AI诊断报告")
            print("=" * 80)
            print(f"\n主机: {hostname}")
            print(f"时间: {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print("\n" + "-" * 80)
            print(analysis)
            print("-" * 80)
        
        # 生成报告文件
        if not args.no_report:
            report_gen = ReportGenerator(args.output_dir)
            
            file_formats = [f for f in args.format if f != 'console']
            if not file_formats:
                file_formats = ['markdown']
            
            files = report_gen.save_report(
                hostname=hostname,
                diagnosis_data=diagnosis_data,
                ai_analysis=analysis,
                formats=file_formats
            )
            
            print(f"\n📄 报告已生成:")
            for fmt, path in files.items():
                print(f"   - {fmt.upper()}: {path}")
        
        logger.info("诊断完成")
        
    except KeyboardInterrupt:
        logger.info("用户中断")
        print("\n\n⚠️ 诊断被用户中断")
    except Exception as e:
        logger.exception("诊断过程中发生错误")
        print(f"\n❌ 诊断失败: {str(e)}")
        if args.verbose:
            raise
    finally:
        ssh_client.disconnect()
        logger.info("SSH连接已断开")


if __name__ == "__main__":
    main()
