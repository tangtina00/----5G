# fiveg_connect.py
# -*- coding: utf-8 -*-

import serial
import time


def _log(log_callback, message: str):
    """统一日志出口"""
    if log_callback:
        try:
            log_callback(message)
        except Exception:
            pass


def _send_at(ser: serial.Serial, cmd: bytes, wait: float, log_callback=None):
    """
    发送 AT 指令 → 等待 → 读取回执
    wait: 必须显式传入，确保 1 秒等待被保留
    """
    ser.write(cmd)
    _log(log_callback, f">> {cmd.decode(errors='ignore').strip()}")
    time.sleep(wait)

    response = ser.read_all().decode("utf-8", errors="ignore").strip()
    if response:
        _log(log_callback, f"<< {response}")
    else:
        _log(log_callback, "<< (no response)")

    return response


def connect(
    com_port: str,
    baudrate: int = 115200,
    timeout: int = 1,
    log_callback=None,
):
    """
    建立 5G 模块连接（AT 初始化流程）

    :param com_port: COM 口，例如 'COM9' 或 '/dev/ttyUSB0'
    :param baudrate: 波特率，默认 115200
    :param timeout: 串口超时（秒）
    :param log_callback: 日志回调函数，例如 GUI 的 log_threadsafe
    """

    _log(log_callback, f"正在打开串口 {com_port} ...")

    try:
        ser = serial.Serial(
            port=com_port,
            baudrate=baudrate,
            timeout=timeout,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            bytesize=serial.EIGHTBITS,
        )
    except serial.SerialException as e:
        _log(log_callback, f"串口打开失败: {e}")
        raise

    if not ser.is_open:
        ser.close()
        raise RuntimeError("串口未能成功打开")

    _log(log_callback, "串口已打开")

    try:
        # ===== AT 初始化流程（严格保留每次 1 秒等待） =====

        _send_at(ser, b"AT+GTUSBMODE=39\r\n", 1, log_callback)
        _send_at(ser, b"AT+GTIPPASS=1\r\n", 1, log_callback)
        _send_at(ser, b"AT+CPIN?\r\n", 1, log_callback)
        _send_at(ser, b"AT+COPS?\r\n", 1, log_callback)
        _send_at(ser, b"AT+CGREG?\r\n", 1, log_callback)
        _send_at(ser, b"AT+CGDCONT?\r\n", 1, log_callback)
        _send_at(ser, b'AT+CGDCONT=1,"IP","CMNET"\r\n', 1, log_callback)

        # RNDIS 启动，原代码是 3 秒，必须保留
        _send_at(ser, b"AT+GTRNDIS=1,1\r\n", 3, log_callback)

        _send_at(ser, b"AT+GTRNDIS?\r\n", 1, log_callback)

        _log(log_callback, "5G 模块 AT 初始化流程完成")

    except serial.SerialException as e:
        _log(log_callback, f"串口通信错误: {e}")
        raise

    finally:
        ser.close()
        _log(log_callback, "串口已关闭")

    return True
