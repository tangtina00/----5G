import pyaudio
import tkinter
import threading
import socket
import numpy as np
from datetime import datetime
import struct

flag_one = False
flag_get_audio = True
flag_audio = True

def butt_audio_off():
    global root,can_mian,flag_audio,stream_out,flag_one,flag_get_audio
    flag_get_audio = True
    flag_one = True
    flag_audio = False
    can_mian.destroy()
    display_gui()
    stream_out.stop_stream()
    stream_out.close()

def audio_data_now():
    global root, can_mian,audio_data,flag_audio,text,data_in,stream_in,audio
    text.insert('insert', "实时音频采集显示已开启！\n")
    text.focus_force()
    text.see(tkinter.END)
    while flag_audio:
        audio_data = np.frombuffer(data_in, dtype=np.int16)
        can_mian.destroy()
        display_gui()
        x = 20
        y = 170
        current_time_only = datetime.now().time()
        text.insert('insert',str(current_time_only)+":"+ str(audio_data)+"\n")
        text.focus_force()
        text.see(tkinter.END)
        for fkm in audio_data:
            rt = fkm
            can_mian.create_line((x, y), (x , y - rt), fill="yellow")
            x = x + 0.5
        root.update()
    stream_in.stop_stream()
    stream_in.close()
    stream_out.stop_stream()
    stream_out.close()
    audio.terminate()
    text.insert('insert', "实时音频采集显示已停止！\n")
    text.focus_force()
    text.see(tkinter.END)

def audio_out():
    global root, flag_audio,stream_in,CHUNK_SIZE,data_in,client_socket,stream_out
    while flag_audio:
        data_in = stream_in.read(CHUNK_SIZE)
        client_socket.sendall(struct.pack('I', len(data_in)))
        client_socket.sendall(data_in)
        data_len = struct.unpack('I', client_socket.recv(4))[0]
        data_out = client_socket.recv(data_len)
        stream_out.write(data_out)

def butt_audio_on():
    global flag_audio,flag_one,flag_get_audio,client_socket
    if flag_get_audio:
        flag_get_audio = False
        if flag_one:
            audio_data_definition()
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.bind(('0.0.0.0', 12345))
        server_socket.listen(10)
        client_socket, addr = server_socket.accept()
        flag_audio = True
        thread1 = threading.Thread(target=audio_out)
        thread1.start()
        audio_data_now()

def display_gui():
    global root,can_mian
    can_mian = tkinter.Canvas(root, width=550, height=340, bg="black")
    can_mian.place(x=100, y=70)
    can_mian.create_line((20, 340), (20, 0), fill="white")
    can_mian.create_line((20, 170), (532, 170), fill="white")
    can_mian.create_line((20, 128), (532, 128), fill="white")
    can_mian.create_line((20, 86), (532, 86), fill="white")
    can_mian.create_line((20, 44), (532, 44), fill="white")
    can_mian.create_line((20, 212), (532, 212), fill="white")
    can_mian.create_line((20, 254), (532, 254), fill="white")
    can_mian.create_line((20, 296), (532, 296), fill="white")
    can_mian.create_line((84, 340), (84, 0), fill="white")
    can_mian.create_line((148, 340), (148, 0), fill="white")
    can_mian.create_line((212, 340), (212, 0), fill="white")
    can_mian.create_line((276, 340), (276, 0), fill="white")
    can_mian.create_line((340, 340), (340, 0), fill="white")
    can_mian.create_line((404, 340), (404, 0), fill="white")
    can_mian.create_line((468, 340), (468, 0), fill="white")
    can_mian.create_line((532, 340), (532, 0), fill="white")

def audio_data_definition():
    global stream_in,CHUNK_SIZE,stream_out,audio
    SAMPLE_RATE = 44100
    CHUNK_SIZE = 1024
    FORMAT = pyaudio.paInt16
    CHANNELS = 1
    audio = pyaudio.PyAudio()
    stream_in = audio.open(format=FORMAT, channels=CHANNELS, rate=SAMPLE_RATE, input=True,
                        frames_per_buffer=CHUNK_SIZE)
    stream_out = audio.open(format=FORMAT, channels=CHANNELS, rate=SAMPLE_RATE, output=True,
                            frames_per_buffer=CHUNK_SIZE)

def main_window():
    global root,text
    audio_data_definition()
    root = tkinter.Tk()
    root.title("audio studio")
    root.geometry("+0+2")
    root.resizable(0, 0)
    root.geometry('1050x460')
    buuton_audio_nowon = tkinter.Button(root, text="开始", bg="skyblue",command=butt_audio_on)
    buuton_audio_nowon.place(x=30, y=130)
    buuton_audio_nowon = tkinter.Button(root, text="停止", bg="pink",command=butt_audio_off)
    buuton_audio_nowon.place(x=30, y=260)
    label = tkinter.Label(root, text="实时音频波形", width=18, height=1, font=20, fg="blue")
    label.place(x=257, y=30)
    label = tkinter.Label(root, text="实时音频数据", width=18, height=1, font=20, fg="blue")
    label.place(x=737, y=30)
    scrollbar1 = tkinter.Scrollbar(root)
    scrollbar1.place(x=1010, y=72, height=340)
    text = tkinter.Text(root, yscrollcommand=scrollbar1.set, fg="blue")
    text['width'] = 50
    text['height'] = 26
    text.place(x=655, y=72)
    scrollbar1.config(command=text.yview)
    display_gui()
    root.mainloop()

if __name__ == '__main__':
main_window()
