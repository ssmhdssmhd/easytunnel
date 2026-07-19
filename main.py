#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EasyTunnel - 内网穿透工具主程序 GUI
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading
import socket
import json
import os
import sys

from port_mapper import PortMapper
from tunnel import TunnelClient, TunnelServer
from test_server import TestServer
from updater import VersionChecker, check_update_async
from ip_monitor import IPMonitor
from ddns_client import DDNSClient
from cf_tunnel import QuickTunnel

__version__ = '1.2.0'
__app_name__ = 'EasyTunnel'
__developer__ = 'MX-ssmhd'
__version_url__ = 'https://raw.githubusercontent.com/ssmhdssmhd/easytunnel/main/version.json'


def get_resource_path(relative_path):
    if getattr(sys, 'frozen', False):
        if hasattr(sys, '_MEIPASS'):
            base_path = sys._MEIPASS
        else:
            base_path = os.path.dirname(sys.executable)
    else:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, relative_path)


def get_config_path():
    if getattr(sys, 'frozen', False):
        return os.path.join(os.path.dirname(sys.executable), 'easytunnel_config.json')
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), 'easytunnel_config.json')


CONFIG_FILE = get_config_path()


class EasyTunnelApp:
    def __init__(self, root):
        self.root = root
        self.root.title("EasyTunnel - 内网穿透工具")
        self.root.geometry("800x650")
        self.root.minsize(750, 600)
        
        self.port_mapper = None
        self.tunnel_client = None
        self.tunnel_server = None
        self.test_server = None
        self.ip_monitor = None
        self.ddns_client = None
        self.quick_tunnel = None
        self.active_mappings = {}
        self.config = self._load_config()
        
        self._setup_style()
        self._create_widgets()
        self._refresh_ip_info()
    
    def _setup_style(self):
        style = ttk.Style()
        try:
            style.theme_use('clam')
        except:
            pass
        
        style.configure('Title.TLabel', font=('Microsoft YaHei', 16, 'bold'))
        style.configure('Subtitle.TLabel', font=('Microsoft YaHei', 10))
        style.configure('Status.TLabel', font=('Microsoft YaHei', 9))
        style.configure('TNotebook', background='#f5f5f5')
        style.configure('TFrame', background='#f5f5f5')
        style.configure('Card.TFrame', background='white')
        style.configure('TLabel', background='#f5f5f5')
        style.configure('CardText.TLabel', background='white')
        style.configure('Accent.TButton', font=('Microsoft YaHei', 10, 'bold'))
    
    def _create_widgets(self):
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        header = ttk.Frame(main_frame)
        header.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(header, text="🌐 EasyTunnel", style='Title.TLabel').pack(side=tk.LEFT)
        self.ip_label = ttk.Label(header, text="", style='Subtitle.TLabel')
        self.ip_label.pack(side=tk.RIGHT, pady=5)
        
        ttk.Label(main_frame, text="让没有公网IP的电脑也能被外网访问", style='Subtitle.TLabel').pack(anchor=tk.W, pady=(0, 10))
        
        notebook = ttk.Notebook(main_frame)
        notebook.pack(fill=tk.BOTH, expand=True)
        
        self._create_upnp_tab(notebook)
        self._create_tunnel_tab(notebook)
        self._create_ip_monitor_tab(notebook)
        self._create_ddns_tab(notebook)
        self._create_cf_tunnel_tab(notebook)
        self._create_server_tab(notebook)
        self._create_log_tab(notebook)
        
        footer = ttk.Frame(main_frame)
        footer.pack(fill=tk.X, pady=(8, 0))
        
        env_text = "内置Python运行环境" if getattr(sys, 'frozen', False) else f"Python {sys.version.split()[0]}"
        ttk.Label(footer, text=f"v{__version__} · {env_text}", style='Status.TLabel').pack(side=tk.LEFT)
        
        btn_group = tk.Frame(footer, bg='#f5f5f5')
        btn_group.pack(side=tk.RIGHT)
        
        tk.Button(btn_group, text="检查更新", command=self._check_update,
                  bg='transparent', fg='#4f46e5', font=('Microsoft YaHei', 9),
                  relief=tk.FLAT, cursor='hand2', bd=0).pack(side=tk.RIGHT, padx=(8, 0))
        tk.Button(btn_group, text="关于", command=self._show_about,
                  bg='transparent', fg='#4f46e5', font=('Microsoft YaHei', 9),
                  relief=tk.FLAT, cursor='hand2', bd=0).pack(side=tk.RIGHT, padx=(8, 0))
    
    def _create_upnp_tab(self, notebook):
        frame = ttk.Frame(notebook, padding=15)
        notebook.add(frame, text="🔌 UPnP端口映射")
        
        info_card = tk.Frame(frame, bg='white', padx=15, pady=12, relief=tk.FLAT, bd=1)
        info_card.pack(fill=tk.X, pady=(0, 15))
        
        tk.Label(info_card, text="💡 通过UPnP自动在路由器上添加端口映射", bg='white', font=('Microsoft YaHei', 9)).pack(anchor=tk.W)
        tk.Label(info_card, text="适用于：路由器支持UPnP，且当前网络是家用宽带环境", bg='white', font=('Microsoft YaHei', 8), fg='#666').pack(anchor=tk.W, pady=(2, 0))
        
        form_frame = tk.Frame(frame, bg='white', padx=15, pady=12, relief=tk.FLAT, bd=1)
        form_frame.pack(fill=tk.X, pady=(0, 15))
        
        tk.Label(form_frame, text="本地服务端口", bg='white', font=('Microsoft YaHei', 9)).grid(row=0, column=0, sticky=tk.W, pady=5)
        self.local_port_var = tk.StringVar(value="8080")
        tk.Entry(form_frame, textvariable=self.local_port_var, width=15).grid(row=0, column=1, sticky=tk.W, padx=10, pady=5)
        
        tk.Label(form_frame, text="外网端口", bg='white', font=('Microsoft YaHei', 9)).grid(row=1, column=0, sticky=tk.W, pady=5)
        self.external_port_var = tk.StringVar(value="8080")
        tk.Entry(form_frame, textvariable=self.external_port_var, width=15).grid(row=1, column=1, sticky=tk.W, padx=10, pady=5)
        
        tk.Label(form_frame, text="协议", bg='white', font=('Microsoft YaHei', 9)).grid(row=2, column=0, sticky=tk.W, pady=5)
        self.protocol_var = tk.StringVar(value="TCP")
        ttk.Combobox(form_frame, textvariable=self.protocol_var, values=["TCP", "UDP"], width=13, state="readonly").grid(row=2, column=1, sticky=tk.W, padx=10, pady=5)
        
        tk.Label(form_frame, text="描述", bg='white', font=('Microsoft YaHei', 9)).grid(row=3, column=0, sticky=tk.W, pady=5)
        self.desc_var = tk.StringVar(value="EasyTunnel映射")
        tk.Entry(form_frame, textvariable=self.desc_var, width=25).grid(row=3, column=1, sticky=tk.W, padx=10, pady=5)
        
        btn_frame = tk.Frame(form_frame, bg='white')
        btn_frame.grid(row=4, column=0, columnspan=2, pady=(10, 0))
        
        tk.Button(btn_frame, text="➕ 添加映射", command=self._add_mapping, 
                  bg='#4f46e5', fg='white', font=('Microsoft YaHei', 9, 'bold'),
                  relief=tk.FLAT, padx=15, pady=6, cursor='hand2').pack(side=tk.LEFT, padx=(0, 8))
        
        tk.Button(btn_frame, text="🔍 刷新列表", command=self._refresh_mappings,
                  bg='#64748b', fg='white', font=('Microsoft YaHei', 9),
                  relief=tk.FLAT, padx=15, pady=6, cursor='hand2').pack(side=tk.LEFT, padx=8)
        
        tk.Button(btn_frame, text="🗑 删除选中", command=self._delete_mapping,
                  bg='#ef4444', fg='white', font=('Microsoft YaHei', 9),
                  relief=tk.FLAT, padx=15, pady=6, cursor='hand2').pack(side=tk.LEFT, padx=8)
        
        list_frame = tk.Frame(frame, bg='white', padx=10, pady=10, relief=tk.FLAT, bd=1)
        list_frame.pack(fill=tk.BOTH, expand=True)
        
        tk.Label(list_frame, text="当前端口映射列表", bg='white', font=('Microsoft YaHei', 10, 'bold')).pack(anchor=tk.W, pady=(0, 8))
        
        columns = ('external', 'internal', 'proto', 'ip', 'desc')
        self.mapping_tree = ttk.Treeview(list_frame, columns=columns, show='headings', height=8)
        
        self.mapping_tree.heading('external', text='外网端口')
        self.mapping_tree.heading('internal', text='内网端口')
        self.mapping_tree.heading('proto', text='协议')
        self.mapping_tree.heading('ip', text='内网IP')
        self.mapping_tree.heading('desc', text='描述')
        
        self.mapping_tree.column('external', width=80, anchor=tk.CENTER)
        self.mapping_tree.column('internal', width=80, anchor=tk.CENTER)
        self.mapping_tree.column('proto', width=60, anchor=tk.CENTER)
        self.mapping_tree.column('ip', width=120, anchor=tk.CENTER)
        self.mapping_tree.column('desc', width=180, anchor=tk.W)
        
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.mapping_tree.yview)
        self.mapping_tree.configure(yscroll=scrollbar.set)
        
        self.mapping_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    
    def _create_tunnel_tab(self, notebook):
        frame = ttk.Frame(notebook, padding=15)
        notebook.add(frame, text="🚇 TCP隧道")
        
        info_card = tk.Frame(frame, bg='white', padx=15, pady=12, relief=tk.FLAT, bd=1)
        info_card.pack(fill=tk.X, pady=(0, 15))
        
        tk.Label(info_card, text="💡 通过公网服务器中转，将内网服务暴露到公网", bg='white', font=('Microsoft YaHei', 9)).pack(anchor=tk.W)
        tk.Label(info_card, text="适用于：有公网服务器，或UPnP不可用的网络环境（如校园网、公司网）", bg='white', font=('Microsoft YaHei', 8), fg='#666').pack(anchor=tk.W, pady=(2, 0))
        
        mode_frame = tk.Frame(frame, bg='white', padx=15, pady=12, relief=tk.FLAT, bd=1)
        mode_frame.pack(fill=tk.X, pady=(0, 15))
        
        tk.Label(mode_frame, text="运行模式", bg='white', font=('Microsoft YaHei', 10, 'bold')).pack(anchor=tk.W, pady=(0, 10))
        
        self.tunnel_mode = tk.StringVar(value="client")
        tk.Radiobutton(mode_frame, text="客户端模式（内网机器运行）", variable=self.tunnel_mode,
                      value="client", bg='white', font=('Microsoft YaHei', 9),
                      command=self._toggle_tunnel_mode).pack(anchor=tk.W)
        tk.Radiobutton(mode_frame, text="服务端模式（公网服务器运行）", variable=self.tunnel_mode,
                      value="server", bg='white', font=('Microsoft YaHei', 9),
                      command=self._toggle_tunnel_mode).pack(anchor=tk.W)
        
        client_frame = tk.Frame(frame, bg='white', padx=15, pady=12, relief=tk.FLAT, bd=1)
        client_frame.pack(fill=tk.X, pady=(0, 15))
        
        self.client_frame = client_frame
        tk.Label(client_frame, text="客户端配置", bg='white', font=('Microsoft YaHei', 10, 'bold')).grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 10))
        
        tk.Label(client_frame, text="服务器地址", bg='white', font=('Microsoft YaHei', 9)).grid(row=1, column=0, sticky=tk.W, pady=5)
        self.server_host_var = tk.StringVar(value=self.config.get('server_host', ''))
        tk.Entry(client_frame, textvariable=self.server_host_var, width=30).grid(row=1, column=1, sticky=tk.W, padx=10, pady=5)
        
        tk.Label(client_frame, text="服务器端口", bg='white', font=('Microsoft YaHei', 9)).grid(row=2, column=0, sticky=tk.W, pady=5)
        self.server_port_var = tk.StringVar(value=str(self.config.get('server_port', 9000)))
        tk.Entry(client_frame, textvariable=self.server_port_var, width=15).grid(row=2, column=1, sticky=tk.W, padx=10, pady=5)
        
        tk.Label(client_frame, text="本地服务地址", bg='white', font=('Microsoft YaHei', 9)).grid(row=3, column=0, sticky=tk.W, pady=5)
        self.local_host_var = tk.StringVar(value="127.0.0.1")
        tk.Entry(client_frame, textvariable=self.local_host_var, width=30).grid(row=3, column=1, sticky=tk.W, padx=10, pady=5)
        
        tk.Label(client_frame, text="本地服务端口", bg='white', font=('Microsoft YaHei', 9)).grid(row=4, column=0, sticky=tk.W, pady=5)
        self.tunnel_local_port_var = tk.StringVar(value="8080")
        tk.Entry(client_frame, textvariable=self.tunnel_local_port_var, width=15).grid(row=4, column=1, sticky=tk.W, padx=10, pady=5)
        
        self.server_frame = tk.Frame(frame, bg='white', padx=15, pady=12, relief=tk.FLAT, bd=1)
        self.server_frame.pack(fill=tk.X, pady=(0, 15))
        self.server_frame.pack_forget()
        
        tk.Label(self.server_frame, text="服务端配置", bg='white', font=('Microsoft YaHei', 10, 'bold')).grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 10))
        
        tk.Label(self.server_frame, text="隧道监听端口", bg='white', font=('Microsoft YaHei', 9)).grid(row=1, column=0, sticky=tk.W, pady=5)
        self.tunnel_listen_var = tk.StringVar(value="9000")
        tk.Entry(self.server_frame, textvariable=self.tunnel_listen_var, width=15).grid(row=1, column=1, sticky=tk.W, padx=10, pady=5)
        
        tk.Label(self.server_frame, text="外部访问端口", bg='white', font=('Microsoft YaHei', 9)).grid(row=2, column=0, sticky=tk.W, pady=5)
        self.tunnel_external_var = tk.StringVar(value="8080")
        tk.Entry(self.server_frame, textvariable=self.tunnel_external_var, width=15).grid(row=2, column=1, sticky=tk.W, padx=10, pady=5)
        
        btn_frame = tk.Frame(frame)
        btn_frame.pack(fill=tk.X, pady=(0, 15))
        
        self.tunnel_status_label = tk.Label(btn_frame, text="● 未连接", fg='#666', font=('Microsoft YaHei', 10))
        self.tunnel_status_label.pack(side=tk.LEFT)
        
        self.tunnel_btn = tk.Button(btn_frame, text="▶ 启动隧道", command=self._toggle_tunnel,
                                   bg='#10b981', fg='white', font=('Microsoft YaHei', 10, 'bold'),
                                   relief=tk.FLAT, padx=20, pady=8, cursor='hand2')
        self.tunnel_btn.pack(side=tk.RIGHT)
        
        self.tunnel_running = False
    
    def _create_server_tab(self, notebook):
        frame = ttk.Frame(notebook, padding=15)
        notebook.add(frame, text="🧪 内置测试服务")
        
        info_card = tk.Frame(frame, bg='white', padx=15, pady=12, relief=tk.FLAT, bd=1)
        info_card.pack(fill=tk.X, pady=(0, 15))
        
        tk.Label(info_card, text="💡 启动一个内置的Web测试服务器，用于验证内网穿透是否生效", bg='white', font=('Microsoft YaHei', 9)).pack(anchor=tk.W)
        
        form_frame = tk.Frame(frame, bg='white', padx=15, pady=12, relief=tk.FLAT, bd=1)
        form_frame.pack(fill=tk.X, pady=(0, 15))
        
        tk.Label(form_frame, text="监听端口", bg='white', font=('Microsoft YaHei', 9)).grid(row=0, column=0, sticky=tk.W, pady=5)
        self.test_port_var = tk.StringVar(value="8080")
        tk.Entry(form_frame, textvariable=self.test_port_var, width=15).grid(row=0, column=1, sticky=tk.W, padx=10, pady=5)
        
        btn_frame = tk.Frame(frame)
        btn_frame.pack(fill=tk.X, pady=(0, 15))
        
        self.test_status_label = tk.Label(btn_frame, text="● 未启动", fg='#666', font=('Microsoft YaHei', 10))
        self.test_status_label.pack(side=tk.LEFT)
        
        self.test_btn = tk.Button(btn_frame, text="▶ 启动测试服务", command=self._toggle_test_server,
                                  bg='#10b981', fg='white', font=('Microsoft YaHei', 10, 'bold'),
                                  relief=tk.FLAT, padx=20, pady=8, cursor='hand2')
        self.test_btn.pack(side=tk.RIGHT)
        
        self.test_running = False
        
        urls_frame = tk.Frame(frame, bg='white', padx=15, pady=12, relief=tk.FLAT, bd=1)
        urls_frame.pack(fill=tk.BOTH, expand=True)
        
        tk.Label(urls_frame, text="访问地址说明", bg='white', font=('Microsoft YaHei', 10, 'bold')).pack(anchor=tk.W, pady=(0, 10))
        
        self.urls_text = scrolledtext.ScrolledText(urls_frame, height=8, font=('Consolas', 9), wrap=tk.WORD)
        self.urls_text.pack(fill=tk.BOTH, expand=True)
        self.urls_text.insert(tk.END, "启动测试服务后，这里会显示访问地址...\n")
        self.urls_text.config(state=tk.DISABLED)
    
    def _create_ip_monitor_tab(self, notebook):
        frame = ttk.Frame(notebook, padding=15)
        notebook.add(frame, text="📡 IP监控")
        
        info_card = tk.Frame(frame, bg='white', padx=15, pady=12, relief=tk.FLAT, bd=1)
        info_card.pack(fill=tk.X, pady=(0, 15))
        
        tk.Label(info_card, text="💡 实时监控公网IP变化，支持多API轮询检测", bg='white', font=('Microsoft YaHei', 9)).pack(anchor=tk.W)
        tk.Label(info_card, text="适用于：动态公网IP环境，IP变化时自动触发通知和DDNS更新", bg='white', font=('Microsoft YaHei', 8), fg='#666').pack(anchor=tk.W, pady=(2, 0))
        
        ip_display = tk.Frame(frame, bg='white', padx=15, pady=15, relief=tk.FLAT, bd=1)
        ip_display.pack(fill=tk.X, pady=(0, 15))
        
        tk.Label(ip_display, text="当前公网IP", bg='white', font=('Microsoft YaHei', 9)).grid(row=0, column=0, sticky=tk.W)
        self.current_ip_label = tk.Label(ip_display, text="未检测", bg='white', font=('Consolas', 16, 'bold'), fg='#4f46e5')
        self.current_ip_label.grid(row=0, column=1, sticky=tk.W, padx=20)
        
        tk.Label(ip_display, text="上次IP", bg='white', font=('Microsoft YaHei', 9)).grid(row=1, column=0, sticky=tk.W, pady=(10, 0))
        self.previous_ip_label = tk.Label(ip_display, text="-", bg='white', font=('Consolas', 10), fg='#666')
        self.previous_ip_label.grid(row=1, column=1, sticky=tk.W, padx=20, pady=(10, 0))
        
        config_frame = tk.Frame(frame, bg='white', padx=15, pady=12, relief=tk.FLAT, bd=1)
        config_frame.pack(fill=tk.X, pady=(0, 15))
        
        tk.Label(config_frame, text="检查间隔(秒)", bg='white', font=('Microsoft YaHei', 9)).grid(row=0, column=0, sticky=tk.W, pady=5)
        self.ip_interval_var = tk.StringVar(value="300")
        tk.Entry(config_frame, textvariable=self.ip_interval_var, width=10).grid(row=0, column=1, sticky=tk.W, padx=10, pady=5)
        
        self.ip_monitor_auto_ddns = tk.BooleanVar(value=False)
        tk.Checkbutton(config_frame, text="IP变化时自动更新DDNS", variable=self.ip_monitor_auto_ddns,
                      bg='white', font=('Microsoft YaHei', 9)).grid(row=1, column=0, columnspan=2, sticky=tk.W, pady=5)
        
        btn_frame = tk.Frame(frame)
        btn_frame.pack(fill=tk.X, pady=(0, 15))
        
        self.ip_monitor_status_label = tk.Label(btn_frame, text="● 未启动", fg='#666', font=('Microsoft YaHei', 10))
        self.ip_monitor_status_label.pack(side=tk.LEFT)
        
        ip_btn_group = tk.Frame(btn_frame)
        ip_btn_group.pack(side=tk.RIGHT)
        
        tk.Button(ip_btn_group, text="🔄 立即检测", command=self._check_ip_now,
                  bg='#64748b', fg='white', font=('Microsoft YaHei', 9),
                  relief=tk.FLAT, padx=15, pady=6, cursor='hand2').pack(side=tk.RIGHT, padx=(8, 0))
        
        self.ip_monitor_btn = tk.Button(ip_btn_group, text="▶ 启动监控", command=self._toggle_ip_monitor,
                                       bg='#10b981', fg='white', font=('Microsoft YaHei', 9, 'bold'),
                                       relief=tk.FLAT, padx=20, pady=6, cursor='hand2')
        self.ip_monitor_btn.pack(side=tk.RIGHT, padx=(8, 0))
        
        history_frame = tk.Frame(frame, bg='white', padx=10, pady=10, relief=tk.FLAT, bd=1)
        history_frame.pack(fill=tk.BOTH, expand=True)
        
        tk.Label(history_frame, text="IP变化历史", bg='white', font=('Microsoft YaHei', 10, 'bold')).pack(anchor=tk.W, pady=(0, 8))
        
        history_columns = ('time', 'ip', 'changed')
        self.ip_history_tree = ttk.Treeview(history_frame, columns=history_columns, show='headings', height=6)
        
        self.ip_history_tree.heading('time', text='时间')
        self.ip_history_tree.heading('ip', text='IP地址')
        self.ip_history_tree.heading('changed', text='变化')
        
        self.ip_history_tree.column('time', width=150, anchor=tk.CENTER)
        self.ip_history_tree.column('ip', width=150, anchor=tk.CENTER)
        self.ip_history_tree.column('changed', width=80, anchor=tk.CENTER)
        
        h_scrollbar = ttk.Scrollbar(history_frame, orient=tk.VERTICAL, command=self.ip_history_tree.yview)
        self.ip_history_tree.configure(yscroll=h_scrollbar.set)
        
        self.ip_history_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        h_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.ip_monitor_running = False
    
    def _create_ddns_tab(self, notebook):
        frame = ttk.Frame(notebook, padding=15)
        notebook.add(frame, text="🌐 DDNS")
        
        info_card = tk.Frame(frame, bg='white', padx=15, pady=12, relief=tk.FLAT, bd=1)
        info_card.pack(fill=tk.X, pady=(0, 15))
        
        tk.Label(info_card, text="💡 动态域名解析，将动态公网IP绑定到固定域名", bg='white', font=('Microsoft YaHei', 9)).pack(anchor=tk.W)
        tk.Label(info_card, text="支持：阿里云DNS / 腾讯云DNSPod / Cloudflare DNS", bg='white', font=('Microsoft YaHei', 8), fg='#666').pack(anchor=tk.W, pady=(2, 0))
        
        provider_frame = tk.Frame(frame, bg='white', padx=15, pady=12, relief=tk.FLAT, bd=1)
        provider_frame.pack(fill=tk.X, pady=(0, 15))
        
        tk.Label(provider_frame, text="DNS服务商", bg='white', font=('Microsoft YaHei', 10, 'bold')).pack(anchor=tk.W, pady=(0, 10))
        
        self.ddns_provider_var = tk.StringVar(value="aliyun")
        providers = [
            ("阿里云 DNS", "aliyun"),
            ("腾讯云 DNSPod", "tencent"),
            ("Cloudflare DNS", "cloudflare"),
        ]
        for text, value in providers:
            tk.Radiobutton(provider_frame, text=text, variable=self.ddns_provider_var,
                          value=value, bg='white', font=('Microsoft YaHei', 9),
                          command=self._toggle_ddns_provider).pack(anchor=tk.W, pady=2)
        
        self.ddns_aliyun_frame = tk.Frame(frame, bg='white', padx=15, pady=12, relief=tk.FLAT, bd=1)
        self.ddns_aliyun_frame.pack(fill=tk.X, pady=(0, 15))
        
        tk.Label(self.ddns_aliyun_frame, text="阿里云配置", bg='white', font=('Microsoft YaHei', 10, 'bold')).grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 10))
        
        tk.Label(self.ddns_aliyun_frame, text="AccessKey ID", bg='white', font=('Microsoft YaHei', 9)).grid(row=1, column=0, sticky=tk.W, pady=5)
        self.aliyun_access_key_var = tk.StringVar(value=self.config.get('aliyun_access_key', ''))
        tk.Entry(self.ddns_aliyun_frame, textvariable=self.aliyun_access_key_var, width=35, show='*').grid(row=1, column=1, sticky=tk.W, padx=10, pady=5)
        
        tk.Label(self.ddns_aliyun_frame, text="AccessKey Secret", bg='white', font=('Microsoft YaHei', 9)).grid(row=2, column=0, sticky=tk.W, pady=5)
        self.aliyun_secret_var = tk.StringVar(value=self.config.get('aliyun_secret', ''))
        tk.Entry(self.ddns_aliyun_frame, textvariable=self.aliyun_secret_var, width=35, show='*').grid(row=2, column=1, sticky=tk.W, padx=10, pady=5)
        
        self.ddns_tencent_frame = tk.Frame(frame, bg='white', padx=15, pady=12, relief=tk.FLAT, bd=1)
        self.ddns_tencent_frame.pack(fill=tk.X, pady=(0, 15))
        self.ddns_tencent_frame.pack_forget()
        
        tk.Label(self.ddns_tencent_frame, text="腾讯云配置", bg='white', font=('Microsoft YaHei', 10, 'bold')).grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 10))
        
        tk.Label(self.ddns_tencent_frame, text="SecretId", bg='white', font=('Microsoft YaHei', 9)).grid(row=1, column=0, sticky=tk.W, pady=5)
        self.tencent_secret_id_var = tk.StringVar(value=self.config.get('tencent_secret_id', ''))
        tk.Entry(self.ddns_tencent_frame, textvariable=self.tencent_secret_id_var, width=35, show='*').grid(row=1, column=1, sticky=tk.W, padx=10, pady=5)
        
        tk.Label(self.ddns_tencent_frame, text="SecretKey", bg='white', font=('Microsoft YaHei', 9)).grid(row=2, column=0, sticky=tk.W, pady=5)
        self.tencent_secret_key_var = tk.StringVar(value=self.config.get('tencent_secret_key', ''))
        tk.Entry(self.ddns_tencent_frame, textvariable=self.tencent_secret_key_var, width=35, show='*').grid(row=2, column=1, sticky=tk.W, padx=10, pady=5)
        
        self.ddns_cloudflare_frame = tk.Frame(frame, bg='white', padx=15, pady=12, relief=tk.FLAT, bd=1)
        self.ddns_cloudflare_frame.pack(fill=tk.X, pady=(0, 15))
        self.ddns_cloudflare_frame.pack_forget()
        
        tk.Label(self.ddns_cloudflare_frame, text="Cloudflare配置", bg='white', font=('Microsoft YaHei', 10, 'bold')).grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 10))
        
        tk.Label(self.ddns_cloudflare_frame, text="API Token", bg='white', font=('Microsoft YaHei', 9)).grid(row=1, column=0, sticky=tk.W, pady=5)
        self.cloudflare_token_var = tk.StringVar(value=self.config.get('cloudflare_token', ''))
        tk.Entry(self.ddns_cloudflare_frame, textvariable=self.cloudflare_token_var, width=35, show='*').grid(row=1, column=1, sticky=tk.W, padx=10, pady=5)
        
        tk.Label(self.ddns_cloudflare_frame, text="Zone ID (可选)", bg='white', font=('Microsoft YaHei', 9)).grid(row=2, column=0, sticky=tk.W, pady=5)
        self.cloudflare_zone_var = tk.StringVar(value=self.config.get('cloudflare_zone', ''))
        tk.Entry(self.ddns_cloudflare_frame, textvariable=self.cloudflare_zone_var, width=35).grid(row=2, column=1, sticky=tk.W, padx=10, pady=5)
        
        domain_frame = tk.Frame(frame, bg='white', padx=15, pady=12, relief=tk.FLAT, bd=1)
        domain_frame.pack(fill=tk.X, pady=(0, 15))
        
        tk.Label(domain_frame, text="域名配置", bg='white', font=('Microsoft YaHei', 10, 'bold')).grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 10))
        
        tk.Label(domain_frame, text="主域名", bg='white', font=('Microsoft YaHei', 9)).grid(row=1, column=0, sticky=tk.W, pady=5)
        self.ddns_domain_var = tk.StringVar(value=self.config.get('ddns_domain', ''))
        tk.Entry(domain_frame, textvariable=self.ddns_domain_var, width=30).grid(row=1, column=1, sticky=tk.W, padx=10, pady=5)
        
        tk.Label(domain_frame, text="子域名", bg='white', font=('Microsoft YaHei', 9)).grid(row=2, column=0, sticky=tk.W, pady=5)
        self.ddns_subdomain_var = tk.StringVar(value=self.config.get('ddns_subdomain', 'home'))
        tk.Entry(domain_frame, textvariable=self.ddns_subdomain_var, width=30).grid(row=2, column=1, sticky=tk.W, padx=10, pady=5)
        
        btn_frame = tk.Frame(frame)
        btn_frame.pack(fill=tk.X)
        
        self.ddns_status_label = tk.Label(btn_frame, text="● 未更新", fg='#666', font=('Microsoft YaHei', 10))
        self.ddns_status_label.pack(side=tk.LEFT)
        
        tk.Button(btn_frame, text="📋 查询记录", command=self._query_ddns_record,
                  bg='#64748b', fg='white', font=('Microsoft YaHei', 9),
                  relief=tk.FLAT, padx=15, pady=6, cursor='hand2').pack(side=tk.RIGHT, padx=(8, 0))
        
        tk.Button(btn_frame, text="🔄 立即更新", command=self._update_ddns_now,
                  bg='#4f46e5', fg='white', font=('Microsoft YaHei', 9, 'bold'),
                  relief=tk.FLAT, padx=20, pady=6, cursor='hand2').pack(side=tk.RIGHT, padx=(8, 0))
    
    def _create_cf_tunnel_tab(self, notebook):
        frame = ttk.Frame(notebook, padding=15)
        notebook.add(frame, text="☁️ CF隧道")
        
        info_card = tk.Frame(frame, bg='white', padx=15, pady=12, relief=tk.FLAT, bd=1)
        info_card.pack(fill=tk.X, pady=(0, 15))
        
        tk.Label(info_card, text="💡 Cloudflare Tunnel 免费内网穿透，无需公网IP和服务器", bg='white', font=('Microsoft YaHei', 9)).pack(anchor=tk.W)
        tk.Label(info_card, text="基于 trycloudflare.com 免费服务，一键生成公网访问地址", bg='white', font=('Microsoft YaHei', 8), fg='#666').pack(anchor=tk.W, pady=(2, 0))
        
        config_frame = tk.Frame(frame, bg='white', padx=15, pady=12, relief=tk.FLAT, bd=1)
        config_frame.pack(fill=tk.X, pady=(0, 15))
        
        tk.Label(config_frame, text="本地服务端口", bg='white', font=('Microsoft YaHei', 9)).grid(row=0, column=0, sticky=tk.W, pady=5)
        self.cf_local_port_var = tk.StringVar(value="8080")
        tk.Entry(config_frame, textvariable=self.cf_local_port_var, width=15).grid(row=0, column=1, sticky=tk.W, padx=10, pady=5)
        
        tk.Label(config_frame, text="隧道令牌(可选)", bg='white', font=('Microsoft YaHei', 9)).grid(row=1, column=0, sticky=tk.W, pady=5)
        self.cf_token_var = tk.StringVar(value=self.config.get('cf_tunnel_token', ''))
        tk.Entry(config_frame, textvariable=self.cf_token_var, width=40, show='*').grid(row=1, column=1, sticky=tk.W, padx=10, pady=5)
        
        tk.Label(config_frame, text="留空使用临时免费隧道 (trycloudflare.com)", bg='white', font=('Microsoft YaHei', 8), fg='#999').grid(row=2, column=1, sticky=tk.W, padx=10, pady=(0, 5))
        
        status_frame = tk.Frame(frame, bg='white', padx=15, pady=15, relief=tk.FLAT, bd=1)
        status_frame.pack(fill=tk.X, pady=(0, 15))
        
        tk.Label(status_frame, text="隧道状态", bg='white', font=('Microsoft YaHei', 9)).grid(row=0, column=0, sticky=tk.W)
        self.cf_tunnel_status = tk.Label(status_frame, text="● 未启动", bg='white', font=('Microsoft YaHei', 10), fg='#666')
        self.cf_tunnel_status.grid(row=0, column=1, sticky=tk.W, padx=20)
        
        tk.Label(status_frame, text="公网地址", bg='white', font=('Microsoft YaHei', 9)).grid(row=1, column=0, sticky=tk.W, pady=(10, 0))
        self.cf_tunnel_url = tk.Label(status_frame, text="-", bg='white', font=('Consolas', 10), fg='#4f46e5', cursor='hand2')
        self.cf_tunnel_url.grid(row=1, column=1, sticky=tk.W, padx=20, pady=(10, 0))
        
        btn_frame = tk.Frame(frame)
        btn_frame.pack(fill=tk.X, pady=(0, 15))
        
        self.cf_tunnel_btn = tk.Button(btn_frame, text="▶ 启动隧道", command=self._toggle_cf_tunnel,
                                       bg='#10b981', fg='white', font=('Microsoft YaHei', 10, 'bold'),
                                       relief=tk.FLAT, padx=20, pady=8, cursor='hand2')
        self.cf_tunnel_btn.pack(side=tk.RIGHT)
        
        tk.Button(btn_frame, text="📥 下载cloudflared", command=self._download_cloudflared,
                  bg='#64748b', fg='white', font=('Microsoft YaHei', 9),
                  relief=tk.FLAT, padx=15, pady=8, cursor='hand2').pack(side=tk.RIGHT, padx=(0, 10))
        
        log_frame = tk.Frame(frame, bg='white', padx=10, pady=10, relief=tk.FLAT, bd=1)
        log_frame.pack(fill=tk.BOTH, expand=True)
        
        tk.Label(log_frame, text="隧道日志", bg='white', font=('Microsoft YaHei', 10, 'bold')).pack(anchor=tk.W, pady=(0, 8))
        
        self.cf_log_text = scrolledtext.ScrolledText(log_frame, font=('Consolas', 9), wrap=tk.WORD, height=6)
        self.cf_log_text.pack(fill=tk.BOTH, expand=True)
        self.cf_log_text.config(state=tk.DISABLED)
        
        self.cf_tunnel_running = False
    
    def _create_log_tab(self, notebook):
        frame = ttk.Frame(notebook, padding=15)
        notebook.add(frame, text="📋 日志")
        
        self.log_text = scrolledtext.ScrolledText(frame, font=('Consolas', 9), wrap=tk.WORD)
        self.log_text.pack(fill=tk.BOTH, expand=True)
        self.log_text.config(state=tk.DISABLED)
        
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(fill=tk.X, pady=(10, 0))
        
        tk.Button(btn_frame, text="清空日志", command=self._clear_log,
                  bg='#64748b', fg='white', font=('Microsoft YaHei', 9),
                  relief=tk.FLAT, padx=15, pady=5, cursor='hand2').pack(side=tk.RIGHT)
    
    def _log(self, message):
        def _append():
            import datetime
            self.log_text.config(state=tk.NORMAL)
            timestamp = datetime.datetime.now().strftime('%H:%M:%S')
            self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
            self.log_text.see(tk.END)
            self.log_text.config(state=tk.DISABLED)
        
        self.root.after(0, _append)
    
    def _clear_log(self):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state=tk.DISABLED)
    
    def _load_config(self):
        try:
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except:
            pass
        return {}
    
    def _save_config(self):
        try:
            config = {
                'server_host': self.server_host_var.get(),
                'server_port': int(self.server_port_var.get()),
                'aliyun_access_key': self.aliyun_access_key_var.get() if hasattr(self, 'aliyun_access_key_var') else '',
                'aliyun_secret': self.aliyun_secret_var.get() if hasattr(self, 'aliyun_secret_var') else '',
                'tencent_secret_id': self.tencent_secret_id_var.get() if hasattr(self, 'tencent_secret_id_var') else '',
                'tencent_secret_key': self.tencent_secret_key_var.get() if hasattr(self, 'tencent_secret_key_var') else '',
                'cloudflare_token': self.cloudflare_token_var.get() if hasattr(self, 'cloudflare_token_var') else '',
                'cloudflare_zone': self.cloudflare_zone_var.get() if hasattr(self, 'cloudflare_zone_var') else '',
                'ddns_domain': self.ddns_domain_var.get() if hasattr(self, 'ddns_domain_var') else '',
                'ddns_subdomain': self.ddns_subdomain_var.get() if hasattr(self, 'ddns_subdomain_var') else '',
                'cf_tunnel_token': self.cf_token_var.get() if hasattr(self, 'cf_token_var') else '',
            }
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
        except:
            pass
    
    def _cf_log(self, message):
        def _append():
            self.cf_log_text.config(state=tk.NORMAL)
            import datetime
            timestamp = datetime.datetime.now().strftime('%H:%M:%S')
            self.cf_log_text.insert(tk.END, f"[{timestamp}] {message}\n")
            self.cf_log_text.see(tk.END)
            self.cf_log_text.config(state=tk.DISABLED)
        self.root.after(0, _append)
    
    def _get_ip_monitor(self):
        if not self.ip_monitor:
            self.ip_monitor = IPMonitor(
                interval=int(self.ip_interval_var.get() or 300),
                history_file=os.path.join(os.path.dirname(CONFIG_FILE), 'ip_history.json')
            )
            self.ip_monitor.on_ip_change = self._on_ip_change
            self.ip_monitor.on_ip_check = self._on_ip_check
        return self.ip_monitor
    
    def _on_ip_change(self, old_ip, new_ip):
        def _update():
            self.current_ip_label.config(text=new_ip)
            self.previous_ip_label.config(text=old_ip or '-')
            self._log(f"⚠️ 公网IP变化: {old_ip} -> {new_ip}")
            
            record = {
                'time': __import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'ip': new_ip,
                'changed': True
            }
            self.ip_history_tree.insert('', 0, values=(record['time'], record['ip'], '是'))
            
            if self.ip_monitor_auto_ddns.get():
                self._log("IP变化，自动更新DDNS...")
                self._update_ddns_now()
        
        self.root.after(0, _update)
    
    def _on_ip_check(self, current_ip, previous_ip):
        def _update():
            self.current_ip_label.config(text=current_ip)
            if previous_ip:
                self.previous_ip_label.config(text=previous_ip)
        
        self.root.after(0, _update)
    
    def _check_ip_now(self):
        def _do():
            self._log("正在检测公网IP...")
            monitor = self._get_ip_monitor()
            ip = monitor.check_now()
            if ip:
                self.root.after(0, lambda: self.current_ip_label.config(text=ip))
                self._log(f"当前公网IP: {ip}")
            else:
                self._log("❌ 获取公网IP失败")
        
        threading.Thread(target=_do, daemon=True).start()
    
    def _toggle_ip_monitor(self):
        if not self.ip_monitor_running:
            self._start_ip_monitor()
        else:
            self._stop_ip_monitor()
    
    def _start_ip_monitor(self):
        try:
            interval = int(self.ip_interval_var.get())
            if interval < 30:
                messagebox.showwarning("提示", "检查间隔不能小于30秒")
                return
            
            monitor = self._get_ip_monitor()
            monitor.interval = interval
            
            if monitor.start():
                self.ip_monitor_running = True
                self.ip_monitor_btn.config(text="⏹ 停止监控", bg='#ef4444')
                self.ip_monitor_status_label.config(text="● 监控中", fg='#10b981')
                self._log(f"IP监控已启动，检查间隔: {interval}秒")
        except ValueError:
            messagebox.showerror("错误", "请输入有效的间隔时间")
    
    def _stop_ip_monitor(self):
        monitor = self._get_ip_monitor()
        monitor.stop()
        self.ip_monitor_running = False
        self.ip_monitor_btn.config(text="▶ 启动监控", bg='#10b981')
        self.ip_monitor_status_label.config(text="● 未启动", fg='#666')
        self._log("IP监控已停止")
    
    def _toggle_ddns_provider(self):
        provider = self.ddns_provider_var.get()
        self.ddns_aliyun_frame.pack_forget()
        self.ddns_tencent_frame.pack_forget()
        self.ddns_cloudflare_frame.pack_forget()
        
        if provider == 'aliyun':
            self.ddns_aliyun_frame.pack(fill=tk.X, pady=(0, 15), before=self.ddns_tencent_frame)
        elif provider == 'tencent':
            self.ddns_tencent_frame.pack(fill=tk.X, pady=(0, 15), before=self.ddns_aliyun_frame)
        elif provider == 'cloudflare':
            self.ddns_cloudflare_frame.pack(fill=tk.X, pady=(0, 15), before=self.ddns_tencent_frame)
    
    def _get_ddns_client(self):
        provider = self.ddns_provider_var.get()
        domain = self.ddns_domain_var.get().strip()
        subdomain = self.ddns_subdomain_var.get().strip()
        
        kwargs = {'domain': domain, 'subdomain': subdomain}
        
        if provider == 'aliyun':
            kwargs['access_key_id'] = self.aliyun_access_key_var.get().strip()
            kwargs['access_key_secret'] = self.aliyun_secret_var.get().strip()
        elif provider == 'tencent':
            kwargs['secret_id'] = self.tencent_secret_id_var.get().strip()
            kwargs['secret_key'] = self.tencent_secret_key_var.get().strip()
        elif provider == 'cloudflare':
            kwargs['api_token'] = self.cloudflare_token_var.get().strip()
            zone = self.cloudflare_zone_var.get().strip()
            if zone:
                kwargs['zone_id'] = zone
        
        return DDNSClient(provider=provider, **kwargs)
    
    def _query_ddns_record(self):
        if not self.ddns_domain_var.get().strip():
            messagebox.showerror("错误", "请输入域名")
            return
        
        def _do():
            self._save_config()
            self._log("正在查询DNS记录...")
            try:
                client = self._get_ddns_client()
                record = client.get_current_record()
                if record:
                    if client.provider == 'cloudflare':
                        ip = record.get('content', '')
                    else:
                        ip = record.get('Value', '')
                    self._log(f"DNS记录: {self.ddns_subdomain_var.get()}.{self.ddns_domain_var.get()} -> {ip}")
                    self.root.after(0, lambda: self.ddns_status_label.config(text=f"● 已解析: {ip}", fg='#10b981'))
                else:
                    self._log("未找到DNS记录")
                    self.root.after(0, lambda: self.ddns_status_label.config(text="● 无记录", fg='#f59e0b'))
            except Exception as e:
                self._log(f"❌ 查询失败: {e}")
                self.root.after(0, lambda: messagebox.showerror("错误", f"查询失败: {e}"))
        
        threading.Thread(target=_do, daemon=True).start()
    
    def _update_ddns_now(self):
        if not self.ddns_domain_var.get().strip():
            messagebox.showerror("错误", "请输入域名")
            return
        
        def _do():
            self._save_config()
            self._log("正在更新DNS记录...")
            self.root.after(0, lambda: self.ddns_status_label.config(text="● 更新中...", fg='#f59e0b'))
            
            try:
                monitor = self._get_ip_monitor()
                ip = monitor.get_current_ip()
                if not ip:
                    ip = monitor.check_now()
                
                if not ip:
                    self._log("❌ 无法获取公网IP")
                    self.root.after(0, lambda: self.ddns_status_label.config(text="● 获取IP失败", fg='#ef4444'))
                    return
                
                client = self._get_ddns_client()
                success = client.update(ip)
                
                if success:
                    self._log(f"✅ DDNS更新成功: {self.ddns_subdomain_var.get()}.{self.ddns_domain_var.get()} -> {ip}")
                    self.root.after(0, lambda: self.ddns_status_label.config(text=f"● 已更新: {ip}", fg='#10b981'))
                else:
                    self._log("❌ DDNS更新失败")
                    self.root.after(0, lambda: self.ddns_status_label.config(text="● 更新失败", fg='#ef4444'))
            except Exception as e:
                self._log(f"❌ 更新失败: {e}")
                self.root.after(0, lambda: messagebox.showerror("错误", f"更新失败: {e}"))
        
        threading.Thread(target=_do, daemon=True).start()
    
    def _get_quick_tunnel(self):
        if not self.quick_tunnel:
            self.quick_tunnel = QuickTunnel()
            self.quick_tunnel.on_url_ready = self._on_cf_tunnel_url
            self.quick_tunnel.on_status_change = self._on_cf_tunnel_status
        return self.quick_tunnel
    
    def _on_cf_tunnel_url(self, url):
        def _update():
            self.cf_tunnel_url.config(text=url)
            self._log(f"🌐 Cloudflare隧道已建立: {url}")
            self.cf_log(f"隧道URL: {url}")
        
        self.root.after(0, _update)
    
    def _on_cf_tunnel_status(self, status, message):
        def _update():
            if status == 'starting':
                self.cf_tunnel_status.config(text="● 连接中...", fg='#f59e0b')
            elif status == 'running':
                self.cf_tunnel_status.config(text="● 运行中", fg='#10b981')
            elif status == 'stopped':
                self.cf_tunnel_status.config(text="● 已停止", fg='#666')
            
            self.cf_log(message)
        
        self.root.after(0, _update)
    
    def _toggle_cf_tunnel(self):
        if not self.cf_tunnel_running:
            self._start_cf_tunnel()
        else:
            self._stop_cf_tunnel()
    
    def _start_cf_tunnel(self):
        try:
            port = int(self.cf_local_port_var.get())
            if not (1 <= port <= 65535):
                messagebox.showerror("错误", "端口号必须在 1-65535 之间")
                return
            
            tunnel = self._get_quick_tunnel()
            
            if not tunnel.is_available():
                if messagebox.askyesno("提示", "未检测到 cloudflared，是否现在下载？"):
                    self._download_cloudflared()
                return
            
            self._save_config()
            self._log(f"启动Cloudflare隧道，本地端口: {port}")
            self.cf_log(f"启动隧道，本地端口: {port}")
            
            tunnel.start(local_port=port)
            
            self.cf_tunnel_running = True
            self.cf_tunnel_btn.config(text="⏹ 停止隧道", bg='#ef4444')
            self.cf_tunnel_status.config(text="● 连接中...", fg='#f59e0b')
            
        except ValueError:
            messagebox.showerror("错误", "请输入有效的端口号")
        except Exception as e:
            messagebox.showerror("错误", f"启动失败: {e}")
    
    def _stop_cf_tunnel(self):
        tunnel = self._get_quick_tunnel()
        tunnel.stop()
        self.cf_tunnel_running = False
        self.cf_tunnel_btn.config(text="▶ 启动隧道", bg='#10b981')
        self.cf_tunnel_status.config(text="● 未启动", fg='#666')
        self.cf_tunnel_url.config(text="-")
        self._log("Cloudflare隧道已停止")
    
    def _download_cloudflared(self):
        tunnel = self._get_quick_tunnel()
        
        def _callback(status, message):
            self.root.after(0, lambda: self.cf_log(message))
            if status == 'done':
                self.root.after(0, lambda: messagebox.showinfo("成功", "cloudflared 下载完成！"))
        
        tunnel.download(_callback)
        self.cf_log("开始下载 cloudflared...")
    
    def _refresh_ip_info(self):
        def _get():
            try:
                local_ip = self._get_local_ip()
                self.root.after(0, lambda: self.ip_label.config(text=f"内网IP: {local_ip}"))
            except:
                pass
        
        threading.Thread(target=_get, daemon=True).start()
    
    def _get_local_ip(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(('8.8.8.8', 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except:
            try:
                return socket.gethostbyname(socket.gethostname())
            except:
                return '127.0.0.1'
    
    def _get_port_mapper(self):
        if not self.port_mapper:
            self.port_mapper = PortMapper()
        return self.port_mapper
    
    def _add_mapping(self):
        try:
            local_port = int(self.local_port_var.get())
            external_port = int(self.external_port_var.get())
            protocol = self.protocol_var.get()
            desc = self.desc_var.get()
            
            if not (1 <= local_port <= 65535) or not (1 <= external_port <= 65535):
                messagebox.showerror("错误", "端口号必须在 1-65535 之间")
                return
            
            self._log(f"正在添加端口映射: {external_port}->{local_port} ({protocol})")
            
            def _do():
                mapper = self._get_port_mapper()
                
                if not mapper.gateway:
                    self._log("正在发现网关设备...")
                    if not mapper.discover_gateway():
                        self.root.after(0, lambda: messagebox.showerror("错误", "未发现支持UPnP的网关设备\n\n请确认：\n1. 路由器已开启UPnP功能\n2. 当前网络支持UPnP"))
                        self._log("错误: 未发现UPnP网关")
                        return
                    self._log(f"发现网关: {mapper.gateway}")
                
                success = mapper.add_port_mapping(external_port, local_port, protocol, desc)
                
                if success:
                    self._log(f"✅ 端口映射添加成功: {external_port} -> {mapper._get_local_ip()}:{local_port}")
                    external_ip = mapper.get_external_ip()
                    if external_ip:
                        self._log(f"🌐 公网访问地址: {external_ip}:{external_port}")
                    self.root.after(0, self._refresh_mappings)
                    self.root.after(0, lambda: messagebox.showinfo("成功", f"端口映射添加成功！\n\n外网端口: {external_port}\n内网端口: {local_port}\n\n公网访问: {external_ip or '获取IP失败'}:{external_port}" if external_ip else "端口映射添加成功！"))
                else:
                    self._log("❌ 端口映射添加失败")
                    self.root.after(0, lambda: messagebox.showerror("失败", "端口映射添加失败\n\n可能原因：\n1. 路由器不支持UPnP\n2. 端口已被占用\n3. 需要管理员权限"))
            
            threading.Thread(target=_do, daemon=True).start()
            
        except ValueError:
            messagebox.showerror("错误", "请输入有效的端口号")
    
    def _refresh_mappings(self):
        def _do():
            mapper = self._get_port_mapper()
            
            if not mapper.gateway:
                if not mapper.discover_gateway():
                    self.root.after(0, lambda: messagebox.showwarning("提示", "未发现UPnP网关设备"))
                    return
            
            mappings = mapper.get_mappings()
            
            def _update():
                for item in self.mapping_tree.get_children():
                    self.mapping_tree.delete(item)
                
                for m in mappings:
                    self.mapping_tree.insert('', tk.END, values=(
                        m['external_port'],
                        m['internal_port'],
                        m['protocol'],
                        m['client'],
                        m['description'],
                    ))
                self._log(f"刷新映射列表，共 {len(mappings)} 条记录")
            
            self.root.after(0, _update)
        
        threading.Thread(target=_do, daemon=True).start()
    
    def _delete_mapping(self):
        selected = self.mapping_tree.selection()
        if not selected:
            messagebox.showwarning("提示", "请先选择要删除的映射")
            return
        
        item = self.mapping_tree.item(selected[0])
        values = item['values']
        external_port = values[0]
        protocol = values[2]
        
        if not messagebox.askyesno("确认", f"确定删除 {protocol} {external_port} 端口映射吗？"):
            return
        
        def _do():
            mapper = self._get_port_mapper()
            success = mapper.delete_port_mapping(external_port, protocol)
            if success:
                self._log(f"已删除端口映射: {protocol} {external_port}")
                self.root.after(0, self._refresh_mappings)
            else:
                self._log(f"删除失败: {protocol} {external_port}")
                self.root.after(0, lambda: messagebox.showerror("错误", "删除失败"))
        
        threading.Thread(target=_do, daemon=True).start()
    
    def _toggle_tunnel_mode(self):
        mode = self.tunnel_mode.get()
        if mode == 'client':
            self.client_frame.pack(fill=tk.X, pady=(0, 15), before=self.server_frame)
            self.server_frame.pack_forget()
        else:
            self.server_frame.pack(fill=tk.X, pady=(0, 15), before=self.client_frame)
            self.client_frame.pack_forget()
    
    def _toggle_tunnel(self):
        if not self.tunnel_running:
            self._start_tunnel()
        else:
            self._stop_tunnel()
    
    def _start_tunnel(self):
        mode = self.tunnel_mode.get()
        
        if mode == 'client':
            try:
                server_host = self.server_host_var.get().strip()
                server_port = int(self.server_port_var.get())
                local_host = self.local_host_var.get().strip()
                local_port = int(self.tunnel_local_port_var.get())
                
                if not server_host:
                    messagebox.showerror("错误", "请输入服务器地址")
                    return
                
                self._save_config()
                self._log(f"启动隧道客户端，连接 {server_host}:{server_port}")
                
                self.tunnel_client = TunnelClient(server_host, server_port, local_host, local_port)
                self.tunnel_client.on_status_change = self._on_tunnel_status
                self.tunnel_client.start()
                
                self.tunnel_running = True
                self.tunnel_btn.config(text="⏹ 停止隧道", bg='#ef4444')
                self._log("隧道客户端已启动")
                
            except ValueError:
                messagebox.showerror("错误", "请输入有效的端口号")
        else:
            try:
                listen_port = int(self.tunnel_listen_var.get())
                external_port = int(self.tunnel_external_var.get())
                
                self._log(f"启动隧道服务端: 隧道端口={listen_port}, 外部端口={external_port}")
                
                self.tunnel_server = TunnelServer(listen_port, external_port)
                self.tunnel_server.start()
                
                self.tunnel_running = True
                self.tunnel_btn.config(text="⏹ 停止隧道", bg='#ef4444')
                self._log("隧道服务端已启动")
                self._log(f"内网客户端连接地址: {self._get_local_ip()}:{listen_port}")
                self._log(f"外部访问端口: {external_port}")
                
            except ValueError:
                messagebox.showerror("错误", "请输入有效的端口号")
    
    def _stop_tunnel(self):
        if self.tunnel_client:
            self.tunnel_client.stop()
            self.tunnel_client = None
        
        if self.tunnel_server:
            self.tunnel_server.stop()
            self.tunnel_server = None
        
        self.tunnel_running = False
        self.tunnel_btn.config(text="▶ 启动隧道", bg='#10b981')
        self.tunnel_status_label.config(text="● 未连接", fg='#666')
        self._log("隧道已停止")
    
    def _on_tunnel_status(self, status):
        def _update():
            if "成功" in status or "已连接" in status:
                self.tunnel_status_label.config(text=f"● {status}", fg='#10b981')
            elif "失败" in status or "断开" in status:
                self.tunnel_status_label.config(text=f"● {status}", fg='#ef4444')
            else:
                self.tunnel_status_label.config(text=f"● {status}", fg='#f59e0b')
            self._log(f"隧道状态: {status}")
        
        self.root.after(0, _update)
    
    def _toggle_test_server(self):
        if not self.test_running:
            self._start_test_server()
        else:
            self._stop_test_server()
    
    def _start_test_server(self):
        try:
            port = int(self.test_port_var.get())
            
            self.test_server = TestServer(port)
            if self.test_server.start():
                self.test_running = True
                self.test_btn.config(text="⏹ 停止测试服务", bg='#ef4444')
                self.test_status_label.config(text="● 运行中", fg='#10b981')
                self._log(f"测试服务器已启动，端口: {port}")
                
                local_ip = self._get_local_ip()
                urls = f"本地访问: http://127.0.0.1:{port}\n"
                urls += f"内网访问: http://{local_ip}:{port}\n"
                urls += f"API接口: http://127.0.0.1:{port}/api/info\n"
                urls += f"\n如果配置了端口映射或隧道后，可通过公网IP访问测试页面验证。"
                
                self.urls_text.config(state=tk.NORMAL)
                self.urls_text.delete(1.0, tk.END)
                self.urls_text.insert(tk.END, urls)
                self.urls_text.config(state=tk.DISABLED)
            else:
                messagebox.showerror("错误", "启动测试服务器失败")
        except ValueError:
            messagebox.showerror("错误", "请输入有效的端口号")
    
    def _stop_test_server(self):
        if self.test_server:
            self.test_server.stop()
            self.test_server = None
        
        self.test_running = False
        self.test_btn.config(text="▶ 启动测试服务", bg='#10b981')
        self.test_status_label.config(text="● 未启动", fg='#666')
        self._log("测试服务器已停止")
    
    def _show_about(self):
        about_win = tk.Toplevel(self.root)
        about_win.title("关于 EasyTunnel")
        about_win.geometry("380x360")
        about_win.resizable(False, False)
        about_win.transient(self.root)
        about_win.grab_set()
        
        try:
            about_win.iconbitmap('')
        except:
            pass
        
        bg_frame = tk.Frame(about_win, bg='white')
        bg_frame.pack(fill=tk.BOTH, expand=True)
        
        tk.Label(bg_frame, text="🌐", bg='white', font=('Arial', 48)).pack(pady=(25, 5))
        tk.Label(bg_frame, text=f"EasyTunnel v{__version__}", bg='white', font=('Microsoft YaHei', 14, 'bold')).pack()
        tk.Label(bg_frame, text="内网穿透工具", bg='white', font=('Microsoft YaHei', 10), fg='#666').pack(pady=(2, 15))
        
        info_frame = tk.Frame(bg_frame, bg='#f8f9fa', padx=20, pady=12)
        info_frame.pack(fill=tk.X, padx=25)
        
        is_frozen = getattr(sys, 'frozen', False)
        env_info = "内置Python运行环境 (免安装)" if is_frozen else f"Python {sys.version.split()[0]}"
        
        tk.Label(info_frame, text=f"运行模式: {env_info}", bg='#f8f9fa', font=('Microsoft YaHei', 9)).pack(anchor=tk.W, pady=2)
        tk.Label(info_frame, text=f"Python版本: {sys.version.split()[0]}", bg='#f8f9fa', font=('Microsoft YaHei', 9)).pack(anchor=tk.W, pady=2)
        tk.Label(info_frame, text=f"运行平台: {sys.platform}", bg='#f8f9fa', font=('Microsoft YaHei', 9)).pack(anchor=tk.W, pady=2)
        
        if is_frozen:
            tk.Label(info_frame, text=f"程序路径: {os.path.dirname(sys.executable)}", bg='#f8f9fa', font=('Microsoft YaHei', 8), fg='#666').pack(anchor=tk.W, pady=(2, 0))
        
        tk.Label(bg_frame, text="让没有公网IP的电脑也能被外网访问", bg='white', font=('Microsoft YaHei', 9), fg='#888').pack(pady=(15, 0))
        
        tk.Button(bg_frame, text="确定", command=about_win.destroy,
                  bg='#4f46e5', fg='white', font=('Microsoft YaHei', 10),
                  relief=tk.FLAT, padx=25, pady=6, cursor='hand2').pack(pady=15)
    
    def _check_update(self):
        self._log("正在检查更新...")
        
        def _on_check_done(checker, info, error):
            self.root.after(0, lambda: self._show_update_dialog(checker, info, error))
        
        check_update_async(__version__, _on_check_done, __version_url__)
    
    def _show_update_dialog(self, checker, info, error):
        win = tk.Toplevel(self.root)
        win.title("检查更新")
        win.geometry("520x560")
        win.resizable(False, True)
        win.transient(self.root)
        win.grab_set()
        
        try:
            win.iconbitmap('')
        except:
            pass
        
        bg_frame = tk.Frame(win, bg='white')
        bg_frame.pack(fill=tk.BOTH, expand=True)
        
        if error:
            tk.Label(bg_frame, text="❌", bg='white', font=('Arial', 42)).pack(pady=(30, 10))
            tk.Label(bg_frame, text="检查更新失败", bg='white', font=('Microsoft YaHei', 14, 'bold')).pack()
            tk.Label(bg_frame, text=str(error), bg='white', font=('Microsoft YaHei', 9), fg='#ef4444',
                     wraplength=400, justify='center').pack(pady=10)
            tk.Button(bg_frame, text="确定", command=win.destroy,
                      bg='#64748b', fg='white', font=('Microsoft YaHei', 10),
                      relief=tk.FLAT, padx=25, pady=6, cursor='hand2').pack(pady=20)
            return
        
        if not info or not checker.has_new_version():
            tk.Label(bg_frame, text="✅", bg='white', font=('Arial', 42)).pack(pady=(30, 10))
            tk.Label(bg_frame, text="已是最新版本", bg='white', font=('Microsoft YaHei', 14, 'bold')).pack()
            tk.Label(bg_frame, text=f"当前版本: v{__version__}", bg='white', font=('Microsoft YaHei', 10), fg='#666').pack(pady=5)
            tk.Label(bg_frame, text=f"开发者: {__developer__}", bg='white', font=('Microsoft YaHei', 9), fg='#888').pack()
            tk.Button(bg_frame, text="确定", command=win.destroy,
                      bg='#10b981', fg='white', font=('Microsoft YaHei', 10),
                      relief=tk.FLAT, padx=25, pady=6, cursor='hand2').pack(pady=20)
            return
        
        latest_ver = checker.get_latest_version()
        release_date = checker.get_release_date()
        developer = checker.get_developer()
        
        tk.Label(bg_frame, text="🎉", bg='white', font=('Arial', 42)).pack(pady=(25, 8))
        tk.Label(bg_frame, text="发现新版本！", bg='white', font=('Microsoft YaHei', 15, 'bold')).pack()
        
        ver_frame = tk.Frame(bg_frame, bg='#fef3c7', padx=20, pady=10)
        ver_frame.pack(fill=tk.X, padx=30, pady=(10, 0))
        
        tk.Label(ver_frame, text=f"v{__version__} → v{latest_ver}",
                 bg='#fef3c7', fg='#92400e', font=('Microsoft YaHei', 11, 'bold')).pack()
        tk.Label(ver_frame, text=f"发布日期: {release_date}",
                 bg='#fef3c7', fg='#92400e', font=('Microsoft YaHei', 9)).pack(pady=(2, 0))
        
        dev_frame = tk.Frame(bg_frame, bg='#f8f9fa', padx=20, pady=8)
        dev_frame.pack(fill=tk.X, padx=30, pady=(10, 0))
        
        tk.Label(dev_frame, text=f"开发者: {developer}",
                 bg='#f8f9fa', font=('Microsoft YaHei', 9)).pack(side=tk.LEFT)
        tk.Button(dev_frame, text="访问主页",
                  command=lambda: checker.open_developer_page(),
                  bg='transparent', fg='#4f46e5', font=('Microsoft YaHei', 9),
                  relief=tk.FLAT, cursor='hand2', bd=0).pack(side=tk.RIGHT)
        
        tk.Label(bg_frame, text="更新内容", bg='white', font=('Microsoft YaHei', 11, 'bold'),
                 anchor=tk.W).pack(fill=tk.X, padx=30, pady=(15, 8))
        
        changelog_frame = tk.Frame(bg_frame, bg='#f8f9fa')
        changelog_frame.pack(fill=tk.BOTH, expand=True, padx=30, pady=(0, 10))
        
        log_text = scrolledtext.ScrolledText(changelog_frame, font=('Microsoft YaHei', 9),
                                             wrap=tk.WORD, bg='#f8f9fa', relief=tk.FLAT, padx=10, pady=8, height=8)
        log_text.pack(fill=tk.BOTH, expand=True)
        
        changelog = checker.get_changelog()
        for item in changelog[:3]:
            ver = item.get('version', '')
            date = item.get('date', '')
            title = item.get('title', '')
            changes = item.get('changes', [])
            
            log_text.insert(tk.END, f"【v{ver}】 {date}\n", 'version')
            if title:
                log_text.insert(tk.END, f"{title}\n", 'title')
            for change in changes:
                log_text.insert(tk.END, f"  • {change}\n", 'change')
            log_text.insert(tk.END, "\n")
        
        log_text.tag_configure('version', foreground='#4f46e5', font=('Microsoft YaHei', 9, 'bold'))
        log_text.tag_configure('title', foreground='#333', font=('Microsoft YaHei', 9))
        log_text.tag_configure('change', foreground='#555')
        log_text.config(state=tk.DISABLED)
        
        btn_frame = tk.Frame(bg_frame, bg='white')
        btn_frame.pack(fill=tk.X, pady=15)
        
        tk.Button(btn_frame, text="稍后再说", command=win.destroy,
                  bg='#64748b', fg='white', font=('Microsoft YaHei', 10),
                  relief=tk.FLAT, padx=20, pady=7, cursor='hand2').pack(side=tk.RIGHT, padx=(10, 30))
        
        tk.Button(btn_frame, text="立即下载",
                  command=lambda: self._open_download_and_close(win, checker),
                  bg='#4f46e5', fg='white', font=('Microsoft YaHei', 10, 'bold'),
                  relief=tk.FLAT, padx=25, pady=7, cursor='hand2').pack(side=tk.RIGHT)
    
    def _open_download_and_close(self, win, checker):
        checker.open_download_page()
        win.destroy()


def main():
    root = tk.Tk()
    app = EasyTunnelApp(root)
    root.mainloop()


if __name__ == '__main__':
    main()
