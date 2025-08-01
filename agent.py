# -*- coding: utf-8 -*-
"""
@Project: llmsec-mcp
@Name: agent.py
@Auth: c1ph3rx13
@Date: 2025/8/1-17:01
@Desc: Execute Kali Linux command asynchronously
@Blog: c1ph3rx13.github.io
"""

import asyncio
import sys
import uuid
from datetime import datetime
from enum import Enum
from typing import Dict, Optional, Any

from fastmcp import FastMCP

from log import MCPLogger

# 初始化 FastMCP 服务和日志记录器
mcp = FastMCP("Kali Agent")
log = MCPLogger().get_logger()


class TaskStatus(Enum):
    """
    命令任务状态枚举类

    定义命令执行任务的生命周期状态：
    - PENDING: 任务已创建但尚未开始执行
    - RUNNING: 任务正在执行中
    - COMPLETED: 任务成功完成
    - FAILED: 任务执行失败
    - CANCELLED: 任务因超时被取消
    """
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class CommandTask:
    """
    命令任务数据模型

    封装单个命令任务的所有状态信息和执行结果
    """

    def __init__(self, task_id: str, command: str):
        """
        初始化命令任务对象

        Args:
            task_id: 任务唯一标识符 (UUID)
            command: 需要执行的shell命令
        """
        self.task_id: str = task_id
        self.command: str = command
        self.status: TaskStatus = TaskStatus.PENDING
        self.result: Optional[str] = None
        self.error: Optional[str] = None
        self.return_code: Optional[int] = None
        self.created_at: datetime = datetime.now()
        self.started_at: Optional[datetime] = None
        self.completed_at: Optional[datetime] = None
        self.process: Optional[asyncio.subprocess.Process] = None


class KaliAgent:
    """
    Kali命令执行核心控制器

    提供异步命令执行、任务状态管理及结果查询功能
    采用任务队列模式管理并发命令执行
    """

    def __init__(self, encoding: Optional[str] = None, max_output_size: Optional[int] = None):
        """
        初始化KaliAgent实例

        Args:
            encoding: 命令输出解码编码 (默认使用系统标准输出编码)
            max_output_size: 输出内容大小限制(字节), None表示无限制
        """
        # 任务存储字典: task_id -> CommandTask
        self._tasks: Dict[str, CommandTask] = {}
        # 正在运行的任务字典: task_id -> asyncio.Task
        self._running_tasks: Dict[str, asyncio.Task] = {}
        # 输出解码编码
        self.encoding: str = encoding or sys.stdout.encoding or 'utf-8'
        # 输出大小限制
        self.max_output_size: Optional[int] = max_output_size

    async def execute(self, command: str, timeout: Optional[float] = None) -> str:
        """
        异步执行shell命令并返回任务ID

        创建新任务并启动执行，立即返回任务ID供后续查询

        Args:
            command: 需要执行的shell命令
            timeout: 命令最大执行时间(秒), 超时将自动终止

        Returns:
            str: 任务唯一标识符(UUID)
        """
        # 生成唯一任务ID
        task_id = str(uuid.uuid4())
        # 创建任务对象并注册
        task = CommandTask(task_id, command)
        self._tasks[task_id] = task

        # 创建异步执行任务
        async_task = asyncio.create_task(
            self._run_command(task_id, timeout)
        )
        self._running_tasks[task_id] = async_task

        log.info(f"New task created: {task_id} | Command: {command}")
        return task_id

    async def _run_command(self, task_id: str, timeout: Optional[float] = None) -> None:
        """
        执行shell命令并管理任务状态

        处理命令执行、超时控制、结果收集及资源清理
        该方法不应被外部直接调用

        Args:
            task_id: 目标任务ID
            timeout: 命令执行超时时间(秒)
        """
        task = self._tasks[task_id]
        try:
            # 更新任务状态为运行中
            task.status = TaskStatus.RUNNING
            task.started_at = datetime.now()
            log.debug(f"Task {task_id} started | Command: {task.command}")

            # 创建子进程执行命令
            process = await asyncio.create_subprocess_shell(
                task.command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            task.process = process

            # 执行命令并处理超时
            try:
                stdout_bytes, stderr_bytes = await asyncio.wait_for(
                    process.communicate(),
                    timeout=timeout
                )
            except asyncio.TimeoutError:
                log.warning(f"Task {task_id} timed out after {timeout}s")
                # 终止进程并等待退出
                process.terminate()
                await process.wait()
                # 更新任务状态
                task.status = TaskStatus.CANCELLED
                task.error = "Command execution timeout"
                task.return_code = -1
                return

            # 记录命令返回码
            task.return_code = process.returncode

            # 处理标准输出
            if stdout_bytes:
                task.result = self._decode_output(stdout_bytes)

            # 处理标准错误
            if stderr_bytes:
                task.error = self._decode_output(stderr_bytes)

            # 根据返回码更新任务状态
            task.status = (
                TaskStatus.COMPLETED
                if process.returncode == 0
                else TaskStatus.FAILED
            )

        except Exception as e:
            # 捕获所有执行异常
            log.error(f"Task {task_id} failed: {str(e)}")
            task.status = TaskStatus.FAILED
            task.error = str(e)
            task.return_code = -1

        finally:
            # 统一清理资源
            task.completed_at = datetime.now()
            task.process = None

            # 从运行中任务列表安全移除
            # 使用 del 替代 pop 避免 asyncio 误报
            # 确保即使任务已被移除也不会报错
            try:
                del self._running_tasks[task_id]
            except KeyError:
                pass  # 任务可能已被其他逻辑移除

            log.info(
                f"Task {task_id} completed | "
                f"Status: {task.status.value} | "
                f"Return code: {task.return_code}"
            )

    def _decode_output(self, output_bytes: bytes) -> str:
        """
        安全解码命令输出

        尝试使用指定编码解码，失败时使用UTF-8替代方案

        Args:
            output_bytes: 原始字节输出

        Returns:
            str: 解码后的字符串
        """
        try:
            return output_bytes.decode(self.encoding, errors='replace')
        except UnicodeDecodeError:
            return output_bytes.decode('utf-8', errors='replace')

    def get_task_result(self, task_id: str) -> Optional[Dict[str, Any]]:
        """
        获取指定任务的执行结果

        返回任务的完整状态信息和执行结果(如已完成)

        Args:
            task_id: 需要查询的任务ID

        Returns:
            Optional[Dict]: 任务结果字典，任务不存在时返回None
        """
        task = self._tasks.get(task_id)
        if not task:
            log.warning(f"Task {task_id} not found")
            return None

        # 构建基础任务信息
        result = {
            "task_id": task.task_id,
            "command": task.command,
            "status": task.status.value,
            "created_at": task.created_at.isoformat(),
            "started_at": task.started_at.isoformat() if task.started_at else None,
            "completed_at": task.completed_at.isoformat() if task.completed_at else None,
            "return_code": task.return_code
        }

        # 仅当任务完成时返回详细结果
        if task.status == TaskStatus.COMPLETED:
            result.update({
                "result": task.result if task.result else "",
                "error": task.error if task.error else ""
            })
        elif task.status == TaskStatus.FAILED:
            result["error"] = task.error.strip() if task.error else "Unknown error"

        return result


# 创建全局KaliAgent实例
agent = KaliAgent()


@mcp.tool(
    name="kali_agent",
    description="Execute Kali Linux command asynchronously",
)
async def execute_command(command: str, timeout: Optional[float] = 500) -> str:
    """
    控制 Kali Linux 执行命令，拥有完全控制 Kali Linux 的权限

    创建命令执行任务并返回任务ID，用于后续结果查询

    Args:
        command: 需要执行的shell命令
        timeout: 命令执行超时时间(秒)

    Returns:
        str: 任务唯一标识符
    """
    task_id = await agent.execute(command, timeout)
    log.info(f"Command execution requested | Task ID: {task_id} | Command: {command}")
    return task_id


@mcp.tool(
    name="get_task_result",
    description="Get result of a command execution task",
)
async def query_task_result(task_id: str) -> Optional[Dict[str, Any]]:
    """
    查询任务执行结果

    获取指定任务的完整执行状态和结果

    Args:
        task_id: 需要查询的任务ID

    Returns:
        Optional[Dict]: 任务结果信息，任务不存在时返回None
    """
    result = agent.get_task_result(task_id)
    if result:
        log.info(f"Task result retrieved | ID: {task_id} | Status: {result['status']}")
    return result


if __name__ == '__main__':
    HOST = '0.0.0.0'
    PORT = 4000

    try:
        log.info(f"Starting Kali Agent server on {HOST}:{PORT}")
        mcp.run(
            transport="streamable-http",
            host=HOST,
            port=PORT,
            log_level="info",
        )
    except KeyboardInterrupt:
        log.error("Server stopped by user (KeyboardInterrupt)")
    except Exception as e:
        log.critical(f"Server startup failed: {str(e)}", exc_info=True)
