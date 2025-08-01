# -*- coding: utf-8 -*-
"""
@Project: llmsec-mcp
@Name: log.py
@Auth: c1ph3rx13
@Date: 2025/7/30-16:56
@Desc: MCP 服务器日志管理模块
@Blog: c1ph3rx13.github.io
"""

from loguru import logger
import sys
import os
from datetime import datetime


class MCPLogger:
    """
    LLM MCP 服务器日志管理类

    基于 Loguru 库实现，提供统一的日志配置和管理功能。
    每次服务器启动都会生成以启动时间命名的日志文件。
    """

    def __init__(
            self,
            log_dir: str = "logs",
            level: str = "INFO",
            rotation: str = "500 MB",
            retention: str = "10 days",
            compression: str = "zip"
    ) -> None:
        """
        初始化并配置日志系统，使用时间戳命名日志文件

        Args:
            log_dir: 日志文件存储目录
            level: 日志级别 (DEBUG, INFO, WARNING, ERROR, CRITICAL)
            rotation: 日志文件轮转策略 (大小或时间)
            retention: 日志文件保留期限
            compression: 日志文件压缩格式
        """
        # 移除默认 handler，防止日志重复输出
        logger.remove()

        # 生成基于当前时间的日志文件名
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file_path = os.path.join(log_dir, f"mcp_server_{timestamp}.log")

        # 定义统一的日志输出格式
        log_format = (
            "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
            "<level>{message}</level>"
        )

        # 配置控制台输出（带颜色）
        logger.add(
            sink=sys.stderr,
            format=log_format,
            level=level,
            colorize=True
        )

        # 确保日志目录存在
        os.makedirs(log_dir, exist_ok=True)

        # 配置文件输出（支持轮转、保留、压缩）
        logger.add(
            sink=log_file_path,
            format=log_format,
            level=level,
            rotation=rotation,
            retention=retention,
            compression=compression,
            enqueue=True
        )

    @staticmethod
    def get_logger():
        """
        获取全局 logger 实例

        Returns:
            loguru.logger: 配置好的全局 logger 实例

        Note:
            此方法返回 Loguru 的全局 logger 实例，
            可在项目任何位置直接使用。
        """
        return logger
