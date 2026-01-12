#!/usr/bin/env python
# -*- coding: utf-8 -*-
import socket
import binascii
import datetime
import tkinter as tk
from tkinter import messagebox, ttk
import configparser
import os
import re
import threading
import traceback  # 用于捕获完整异常栈

# 配置
INI_PATH = "config.ini"
MAX_HISTORY = 10  # 最大历史记录数

# 初始化配置文件
config = configparser.ConfigParser()
if not os.path.exists(INI_PATH):
    config["Network"] = {"history_ips": "", "history_coms": ""}
    with open(INI_PATH, "w") as f:
        config.write(f)
config.read(INI_PATH)

IPV4_REGEX = re.compile(
    r"^((25[0-5]|2[0-4][0-9]|1\d\d|[1-9]?\d)\.){3}(25[0-5]|2[0-4][0-9]|1\d\d|[1-9]?\d)$"
)
COM_REGEX = re.compile(r"^(COM\d+|/dev/tty\S+)$", re.IGNORECASE)

# 全局引用（将在 main_window 中初始化）
combo_host = None
combo_com = None
log_text = None
app_root = None


# ====== 日志输出（线程安全） ======
def log_append(message: str):
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_text.config(state="normal")
    log_text.insert(tk.END, f"[{timestamp}] {message}\n")
    log_text.see(tk.END)
    log_text.config(state="disabled")


def log(message: str):
    if app_root is None:
        print(message)
        return
    try:
        app_root.after(0, lambda: log_append(message))
    except RuntimeError:
        print(message)


def log_threadsafe(message: str):
    log(message)


# ====== 历史保存通用函数 ======
def _get_history_list(key: str):
    raw = config["Network"].get(key, "")
    return [x for x in raw.split(",") if x]


def _save_history_value(key: str, value: str, max_items=MAX_HISTORY):
    values = _get_history_list(key)
    if value in values:
        values.remove(value)
    values.insert(0, value)
    values = values[:max_items]
    config["Network"][key] = ",".join(values)
    with open(INI_PATH, "w") as f:
        config.write(f)


def save_ip_history(ip: str):
    _save_history_value("history_ips", ip)
    combo_host["values"] = _get_history_list("history_ips")


def save_com_history(com: str):
    _save_history_value("history_coms", com)
    combo_com["values"] = _get_history_list("history_coms")


# ====== 验证函数 ======
def validate_ip_format(ip: str) -> bool:
    return bool(IPV4_REGEX.match(ip))


def validate_com_format(com: str) -> bool:
    return bool(COM_REGEX.match(com))


# ====== 保存按钮（同时保存 IP & COM） ======
def on_save():
    ip = combo_host.get().strip()
    com = combo_com.get().strip()

    if ip:
        if not validate_ip_format(ip):
            messagebox.showerror("格式错误", f"IP 地址格式无效: {ip}")
            return
        save_ip_history(ip)

    if com:
        if not validate_com_format(com):
            messagebox.showerror("格式错误", f"COM 口格式无效: {com}\n示例: COM3 或 /dev/ttyUSB0")
            return
        save_com_history(com)

    if not ip and not com:
        messagebox.showwarning("输入错误", "请输入 IP 或 COM 再保存")
        return

    messagebox.showinfo("保存成功", "已保存输入到历史记录。")


# ====== 5G 连接按钮回调（预留调用 fiveg_connect） ======
def on_5g_connect():
    com = combo_com.get().strip()
    if not com:
        messagebox.showwarning("参数错误", "请先输入 COM 口（例如 COM3 或 /dev/ttyUSB0）")
        return
    if not validate_com_format(com):
        messagebox.showerror("格式错误", f"COM 口格式无效: {com}")
        return

    save_com_history(com)

    try:
        import fiveg_connect
    except ImportError:
        log(f"fiveg_connect 模块未找到：无法建立 5G 连接（COM={com}）。")
        messagebox.showerror("模块缺失", "fiveg_connect 模块未找到，请先提供该模块。")
        return

    def _connect_thread():
        try:
            try:
                fiveg_connect.connect(com, log_callback=log_threadsafe)
                log(f"fiveg_connect.connect(com='{com}', log_callback=...) 调用完成。")
            except TypeError:
                try:
                    fiveg_connect.connect(com, log_threadsafe)
                    log(f"fiveg_connect.connect(com='{com}', log_threadsafe) 调用完成。")
                except Exception as e2:
                    log(f"fiveg_connect.connect 调用失败：{e2}\n{traceback.format_exc()}")
        except Exception as e:
            log(f"5G 连接线程异常：{e}\n{traceback.format_exc()}")

    threading.Thread(target=_connect_thread, daemon=True).start()
    log(f"正在尝试建立 5G 连接（COM={com}），请查看日志以获取进度信息...")


# ====== 通用 TCP 发送函数（改为在后台线程执行，且保留并记录真实异常栈） ======
def send_command(hex_str: str, label: str):
    host = combo_host.get().strip()
    if not host:
        messagebox.showwarning("参数错误", "请先输入 HOST/IP")
        return

    if not validate_ip_format(host):
        messagebox.showerror("格式错误", f"IP 地址格式无效: {host}")
        return

    save_ip_history(host)

    # 后台线程发送，防止阻塞 UI
    def _send_thread():
        tcp = None
        try:
            addr = (host, 1030)  # 端口固定 1030
            tcp = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            # 去掉超时设置：使用阻塞模式（默认）
            # tcp.settimeout(5)

            try:
                tcp.connect(addr)
            except Exception as e_conn:
                # 记录连接失败的原始异常和完整堆栈
                extra = ""
                if hasattr(e_conn, "errno"):
                    extra = f" errno={e_conn.errno}"
                log(f"{label} 连接失败（原始异常: {repr(e_conn)}{extra}）\n{traceback.format_exc()}")
                try:
                    tcp.close()
                except Exception:
                    pass
                return

            try:
                data_out = binascii.a2b_hex(hex_str)
            except Exception as e_hex:
                log(f"{label} hex 转换失败（原始异常: {repr(e_hex)}）\n{traceback.format_exc()}")
                try:
                    tcp.close()
                except Exception:
                    pass
                return

            try:
                tcp.sendall(data_out)
            except Exception as e_send:
                log(f"{label} 发送失败（原始异常: {repr(e_send)}）\n{traceback.format_exc()}")
                try:
                    tcp.close()
                except Exception:
                    pass
                return

            # 接收响应（阻塞等待，直到有数据或远端关闭连接）
            response = b""
            try:
                # 一次读取（阻塞），如果需要读取直到连接关闭可以循环读取
                response = tcp.recv(4096)
            except Exception as e_recv:
                log(f"{label} 接收异常（原始异常: {repr(e_recv)}）\n{traceback.format_exc()}")

            try:
                tcp.close()
            except Exception:
                pass

            if response:
                try:
                    rsp_hex = binascii.b2a_hex(response).decode("ascii")
                except Exception as e_dec:
                    log(f"{label} 响应解码失败（原始异常: {repr(e_dec)}）\n{traceback.format_exc()}")
                    rsp_hex = "<无法解码响应>"
                log(f"{label} -> 发送: {hex_str}, 响应: {rsp_hex}")
            else:
                log(f"{label} -> 发送: {hex_str}, 无响应（或对方在阻塞模式下未返回数据）。如需避免无限等待请考虑设置超时或使用非阻塞/select。")
        except Exception as e:
            # 捕获任何未预见的异常并记录完整堆栈
            log(f"{label} 未处理异常（原始异常: {repr(e)}）\n{traceback.format_exc()}")
        finally:
            try:
                if tcp:
                    tcp.close()
            except Exception:
                pass

    threading.Thread(target=_send_thread, daemon=True).start()



# ====== 功能函数 ======
def light_on():
    send_command("04050000FF008C6F", "灯光打开")


def light_off():
    send_command("040500000000CD9F", "灯光关闭")


def power_on():
    send_command("03050001FF00DC18", "合闸")


def power_off():
    send_command("0305000100009DE8", "断闸")


def volume_plus():
    send_command("01060001000259CB", "音量加")


def volume_minus():
    send_command("01060001000119CA", "音量减")


def volume_off():
    send_command("010600010003980B", "静音")


def stop():
    send_command("010600010004D9C9", "关机")


# ====== 主界面 ======
def main_window():
    global combo_host, combo_com, log_text, app_root

    app_root = tk.Tk()
    app_root.title("设备控制（带 IP/COM 验证 + 历史保存 + 5G 预留）")
    app_root.geometry("900x540")
    app_root.resizable(True, True)

    frame_top = tk.Frame(app_root, padx=10, pady=10)
    frame_top.grid(row=0, column=0, columnspan=3, sticky="ew")

    tk.Label(frame_top, text="HOST/IP:", font=("Arial", 11)).pack(side="left")

    history_ips = config["Network"].get("history_ips", "")
    ip_values = [x for x in history_ips.split(",") if x]
    combo_host = ttk.Combobox(frame_top, values=ip_values, font=("Arial", 11), width=16)
    combo_host.pack(side="left", padx=5)

    # 自动填充：若有历史则把最近一条设为默认显示
    if ip_values:
        combo_host.set(ip_values[0])

    tk.Label(frame_top, text="COM:", font=("Arial", 11)).pack(side="left", padx=(10, 0))

    history_coms = config["Network"].get("history_coms", "")
    com_values = [x for x in history_coms.split(",") if x]
    combo_com = ttk.Combobox(frame_top, values=com_values, font=("Arial", 11), width=16)
    combo_com.pack(side="left", padx=5)

    # 自动填充 COM 最近一条
    if com_values:
        combo_com.set(com_values[0])

    btn_save = tk.Button(frame_top, text="保存", font=("Arial", 11), command=on_save, width=8)
    btn_save.pack(side="left", padx=8)

    tk.Label(frame_top, text="端口固定 1030", font=("Arial", 10)).pack(side="left", padx=10)

    btn_5g = tk.Button(frame_top, text="5G 连接", font=("Arial", 11), command=on_5g_connect, width=10)
    btn_5g.pack(side="right", padx=5)

    btn_font = ("Arial", 12)
    btn_width = 10

    frame_light = tk.LabelFrame(app_root, text="灯光控制", padx=10, pady=10)
    frame_light.grid(row=1, column=0, padx=10, pady=5, sticky="nsew")
    tk.Button(frame_light, text="打开", font=btn_font, width=btn_width, bg="#50FFB0", command=light_on).pack(pady=3)
    tk.Button(frame_light, text="关闭", font=btn_font, width=btn_width, bg="#BCD2EE", command=light_off).pack(pady=3)

    frame_power = tk.LabelFrame(app_root, text="断/合闸控制", padx=10, pady=10)
    frame_power.grid(row=1, column=1, padx=10, pady=5, sticky="nsew")
    tk.Button(frame_power, text="合闸", font=btn_font, width=btn_width, bg="#50FFB0", command=power_on).pack(pady=3)
    tk.Button(frame_power, text="断闸", font=btn_font, width=btn_width, bg="#BCD2EE", command=power_off).pack(pady=3)

    frame_volume = tk.LabelFrame(app_root, text="音量控制", padx=10, pady=10)
    frame_volume.grid(row=1, column=2, padx=10, pady=5, sticky="nsew")
    tk.Button(frame_volume, text="音量+", font=btn_font, width=btn_width, bg="#50FFB0", command=volume_plus).pack(pady=3)
    tk.Button(frame_volume, text="音量-", font=btn_font, width=btn_width, bg="#BCD2EE", command=volume_minus).pack(pady=3)
    tk.Button(frame_volume, text="静音", font=btn_font, width=btn_width, bg="#FF8888", command=volume_off).pack(pady=3)

    frame_misc = tk.Frame(app_root, padx=10, pady=10)
    frame_misc.grid(row=2, column=0, columnspan=3, sticky="ew")
    tk.Button(frame_misc, text="关机", font=btn_font, width=15, bg="#FF6666", command=stop).pack()

    frame_log = tk.LabelFrame(app_root, text="操作日志", padx=5, pady=5)
    frame_log.grid(row=3, column=0, columnspan=3, padx=10, pady=10, sticky="nsew")

    log_text_local = tk.Text(frame_log, height=12, state="disabled", wrap="word")
    log_text_local.pack(side="left", fill="both", expand=True)
    scrollbar = tk.Scrollbar(frame_log, command=log_text_local.yview)
    scrollbar.pack(side="right", fill="y")
    log_text_local.config(yscrollcommand=scrollbar.set)

    log_text = log_text_local  # type: ignore

    app_root.grid_columnconfigure(0, weight=1)
    app_root.grid_columnconfigure(1, weight=1)
    app_root.grid_columnconfigure(2, weight=1)
    app_root.grid_rowconfigure(3, weight=1)

    app_root.mainloop()


if __name__ == "__main__":
    main_window()
