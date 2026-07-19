#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cloudflare Tunnel 集成模块
- 一键启动免费隧道
- 自动生成公网访问地址
- 支持 trycloudflare.com 免费隧道
- 支持自定义域名（需要Cloudflare账户）
"""

import subprocess
import threading
import os
import sys
import shutil
import urllib.request
import json
import logging
import platform
import tempfile
import re

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class CloudflareTunnel:
    """Cloudflare Tunnel 管理器"""
    
    def __init__(self):
        self.process = None
        self._running = False
        self.tunnel_url = None
        self.local_url = None
        self.on_status_change = None
        self.on_url_ready = None
        self._output_thread = None
        self._cloudflared_path = None
    
    def _get_cloudflared_path(self):
        """获取cloudflared可执行文件路径"""
        if self._cloudflared_path:
            return self._cloudflared_path
        
        if getattr(sys, 'frozen', False):
            base_path = os.path.dirname(sys.executable)
            exe_name = 'cloudflared.exe' if platform.system() == 'Windows' else 'cloudflared'
            full_path = os.path.join(base_path, exe_name)
            if os.path.exists(full_path):
                self._cloudflared_path = full_path
                return full_path
        
        cloudflared = shutil.which('cloudflared')
        if cloudflared:
            self._cloudflared_path = cloudflared
            return cloudflared
        
        return None
    
    def is_cloudflared_available(self):
        """检查cloudflared是否可用"""
        return self._get_cloudflared_path() is not None
    
    def _get_download_url(self):
        """获取cloudflared下载地址"""
        system = platform.system().lower()
        machine = platform.machine().lower()
        
        base_url = "https://github.com/cloudflare/cloudflared/releases/latest/download"
        
        if system == 'windows':
            if '64' in machine:
                return f"{base_url}/cloudflared-windows-amd64.exe"
            else:
                return f"{base_url}/cloudflared-windows-386.exe"
        elif system == 'darwin':
            if 'arm' in machine or 'aarch64' in machine:
                return f"{base_url}/cloudflared-darwin-arm64.tgz"
            else:
                return f"{base_url}/cloudflared-darwin-amd64.tgz"
        else:
            if 'arm' in machine or 'aarch64' in machine:
                return f"{base_url}/cloudflared-linux-arm64"
            elif '386' in machine or 'i686' in machine:
                return f"{base_url}/cloudflared-linux-386"
            else:
                return f"{base_url}/cloudflared-linux-amd64"
    
    def download_cloudflared(self, callback=None):
        """下载cloudflared"""
        def _download():
            try:
                url = self._get_download_url()
                system = platform.system().lower()
                
                if callback:
                    callback('downloading', '正在下载 cloudflared...')
                
                base_dir = os.path.dirname(os.path.abspath(__file__))
                if getattr(sys, 'frozen', False):
                    base_dir = os.path.dirname(sys.executable)
                
                exe_name = 'cloudflared.exe' if system == 'windows' else 'cloudflared'
                save_path = os.path.join(base_dir, exe_name)
                
                def _progress(block_num, block_size, total_size):
                    if callback:
                        downloaded = block_num * block_size
                        percent = min(100, int(downloaded * 100 / total_size)) if total_size > 0 else 0
                        callback('progress', f"下载中: {percent}%")
                
                urllib.request.urlretrieve(url, save_path, _progress)
                
                if system != 'windows':
                    os.chmod(save_path, 0o755)
                
                self._cloudflared_path = save_path
                
                if callback:
                    callback('done', '下载完成')
                
                return True
            except Exception as e:
                logger.error(f"下载 cloudflared 失败: {e}")
                if callback:
                    callback('error', f"下载失败: {str(e)}")
                return False
        
        threading.Thread(target=_download, daemon=True).start()
        return True
    
    def _parse_tunnel_url(self, line):
        """从输出中解析隧道URL"""
        patterns = [
            r'https://[a-zA-Z0-9-]+\.trycloudflare\.com',
            r'https://[a-zA-Z0-9.-]+\.trycloudflare\.com',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, line)
            if match:
                return match.group(0)
        return None
    
    def _monitor_output(self):
        """监控进程输出"""
        try:
            for line in self.process.stdout:
                line = line.strip()
                if line:
                    logger.debug(f"cloudflared: {line}")
                    
                    url = self._parse_tunnel_url(line)
                    if url and not self.tunnel_url:
                        self.tunnel_url = url
                        logger.info(f"隧道已建立: {url}")
                        if self.on_url_ready:
                            try:
                                self.on_url_ready(url)
                            except Exception as e:
                                logger.error(f"URL就绪回调失败: {e}")
                    
                    if self.on_status_change:
                        try:
                            self.on_status_change('running', line)
                        except Exception as e:
                            logger.error(f"状态变化回调失败: {e}")
        except Exception as e:
            logger.error(f"监控输出异常: {e}")
    
    def start(self, local_url='http://127.0.0.1:8080', tunnel_name=None, hostname=None, tunnel_token=None):
        """启动隧道
        
        Args:
            local_url: 本地服务地址
            tunnel_name: 隧道名称（命名隧道模式）
            hostname: 自定义域名（需要Cloudflare账户）
            tunnel_token: 隧道令牌（从Cloudflare控制台获取）
        """
        if self._running:
            return False
        
        cloudflared = self._get_cloudflared_path()
        if not cloudflared:
            raise RuntimeError("cloudflared 未安装，请先下载")
        
        self.local_url = local_url
        self.tunnel_url = None
        
        cmd = [cloudflared]
        
        if tunnel_token:
            cmd.extend(['tunnel', '--no-autoupdate', 'run', '--token', tunnel_token])
        else:
            cmd.extend(['tunnel', '--no-autoupdate'])
            
            if hostname:
                cmd.extend(['--hostname', hostname])
            
            cmd.extend(['--url', local_url])
        
        try:
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1
            )
            
            self._running = True
            logger.info(f"cloudflared 已启动，本地地址: {local_url}")
            
            if self.on_status_change:
                try:
                    self.on_status_change('starting', '正在建立隧道...')
                except Exception as e:
                    logger.error(f"状态变化回调失败: {e}")
            
            self._output_thread = threading.Thread(target=self._monitor_output, daemon=True)
            self._output_thread.start()
            
            return True
        except Exception as e:
            logger.error(f"启动隧道失败: {e}")
            self._running = False
            raise RuntimeError(f"启动隧道失败: {e}")
    
    def stop(self):
        """停止隧道"""
        if not self._running:
            return False
        
        try:
            if self.process:
                self.process.terminate()
                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                
                self.process = None
            
            self._running = False
            self.tunnel_url = None
            
            logger.info("隧道已停止")
            
            if self.on_status_change:
                try:
                    self.on_status_change('stopped', '隧道已停止')
                except Exception as e:
                    logger.error(f"状态变化回调失败: {e}")
            
            return True
        except Exception as e:
            logger.error(f"停止隧道失败: {e}")
            return False
    
    def is_running(self):
        """检查隧道是否运行中"""
        return self._running and self.process and self.process.poll() is None
    
    def get_tunnel_url(self):
        """获取隧道URL"""
        return self.tunnel_url
    
    def get_local_url(self):
        """获取本地URL"""
        return self.local_url


class QuickTunnel:
    """快速隧道 - 使用 trycloudflare.com 免费服务"""
    
    def __init__(self):
        self.tunnel = CloudflareTunnel()
        self.on_url_ready = None
        self.on_status_change = None
    
    def start(self, local_port=8080):
        """启动快速隧道"""
        local_url = f"http://127.0.0.1:{local_port}"
        
        self.tunnel.on_url_ready = self._on_url_ready
        self.tunnel.on_status_change = self._on_status_change
        
        return self.tunnel.start(local_url)
    
    def _on_url_ready(self, url):
        if self.on_url_ready:
            self.on_url_ready(url)
    
    def _on_status_change(self, status, message):
        if self.on_status_change:
            self.on_status_change(status, message)
    
    def stop(self):
        """停止隧道"""
        return self.tunnel.stop()
    
    def is_running(self):
        """检查是否运行中"""
        return self.tunnel.is_running()
    
    def get_url(self):
        """获取公网URL"""
        return self.tunnel.get_tunnel_url()
    
    def is_available(self):
        """检查cloudflared是否可用"""
        return self.tunnel.is_cloudflared_available()
    
    def download(self, callback=None):
        """下载cloudflared"""
        return self.tunnel.download_cloudflared(callback)
