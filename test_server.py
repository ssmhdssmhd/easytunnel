#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
内置测试Web服务器
用于验证内网穿透是否成功
"""

import http.server
import socketserver
import socket
import threading
import json
import time


class TestHandler(http.server.SimpleHTTPRequestHandler):
    """测试页面处理器"""
    
    def do_GET(self):
        if self.path == '/' or self.path == '/index.html':
            self._send_test_page()
        elif self.path == '/api/info':
            self._send_info()
        elif self.path == '/api/headers':
            self._send_headers()
        else:
            self.send_error(404)
    
    def _send_test_page(self):
        page = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>EasyTunnel - 测试页面</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            color: #fff;
        }}
        .container {{
            text-align: center;
            padding: 40px;
            background: rgba(255,255,255,0.1);
            border-radius: 20px;
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255,255,255,0.2);
            max-width: 500px;
            margin: 20px;
        }}
        .icon {{ font-size: 5rem; margin-bottom: 20px; }}
        h1 {{ font-size: 2rem; margin-bottom: 15px; }}
        .status {{ 
            display: inline-block;
            padding: 8px 20px;
            background: #10b981;
            border-radius: 20px;
            font-weight: bold;
            margin-bottom: 20px;
        }}
        .info {{ 
            text-align: left; 
            background: rgba(0,0,0,0.2);
            padding: 20px;
            border-radius: 10px;
            margin-top: 20px;
        }}
        .info p {{ margin: 8px 0; font-size: 0.95rem; }}
        .info span {{ color: #fbbf24; font-weight: bold; }}
        .footer {{ margin-top: 20px; font-size: 0.85rem; opacity: 0.7; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="icon">🎉</div>
        <h1>内网穿透测试成功！</h1>
        <div class="status">连接正常</div>
        <p>如果你能看到这个页面，说明内网穿透已经成功工作了！</p>
        <div class="info">
            <p>访问IP: <span>{self.client_address[0]}</span></p>
            <p>服务器时间: <span>{time.strftime('%Y-%m-%d %H:%M:%S')}</span></p>
            <p>本地端口: <span>{self.server.server_address[1]}</span></p>
        </div>
        <p class="footer">EasyTunnel - 简易内网穿透工具</p>
    </div>
</body>
</html>"""
        
        content = page.encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', len(content))
        self.end_headers()
        self.wfile.write(content)
    
    def _send_info(self):
        info = {
            'success': True,
            'client_ip': self.client_address[0],
            'server_time': time.strftime('%Y-%m-%d %H:%M:%S'),
            'local_port': self.server.server_address[1],
            'message': '内网穿透工作正常！',
        }
        content = json.dumps(info, ensure_ascii=False).encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', len(content))
        self.end_headers()
        self.wfile.write(content)
    
    def _send_headers(self):
        headers = {}
        for key, val in self.headers.items():
            headers[key] = val
        content = json.dumps(headers, ensure_ascii=False, indent=2).encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', len(content))
        self.end_headers()
        self.wfile.write(content)
    
    def log_message(self, format, *args):
        pass


class TestServer:
    """测试服务器"""
    
    def __init__(self, port=8080):
        self.port = port
        self.httpd = None
        self.thread = None
        self.running = False
    
    def start(self):
        """启动服务器"""
        try:
            self.httpd = socketserver.ThreadingTCPServer(('0.0.0.0', self.port), TestHandler)
            self.httpd.allow_reuse_address = True
            self.running = True
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()
            return True
        except Exception as e:
            print(f"启动测试服务器失败: {e}")
            return False
    
    def _run(self):
        try:
            self.httpd.serve_forever()
        except:
            pass
    
    def stop(self):
        """停止服务器"""
        self.running = False
        try:
            if self.httpd:
                self.httpd.shutdown()
        except:
            pass
    
    def get_local_ip(self):
        """获取内网IP"""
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
