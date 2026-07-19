#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
公网IP监控模块
- 实时检测公网IP变化
- 支持多个IP查询API
- IP变化时触发回调
- 历史记录保存
"""

import threading
import time
import urllib.request
import urllib.error
import socket
import json
import os
import logging
from datetime import datetime

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class IPMonitor:
    """公网IP监控器"""
    
    IP_APIS = [
        ('https://api.ipify.org', 'text'),
        ('https://ipv4.icanhazip.com', 'text'),
        ('https://api-ipv4.ip.sb/ip', 'text'),
        ('https://ip.3322.net', 'text'),
        ('https://4.ipw.cn', 'text'),
    ]
    
    def __init__(self, interval=300, history_file='ip_history.json'):
        self.interval = interval
        self.history_file = history_file
        self.current_ip = None
        self.previous_ip = None
        self.history = []
        self._running = False
        self._thread = None
        self._stop_event = threading.Event()
        self.on_ip_change = None
        self.on_ip_check = None
    
    def get_public_ip(self):
        """获取公网IP，使用多个API轮询"""
        for url, resp_type in self.IP_APIS:
            try:
                req = urllib.request.Request(url, headers={
                    'User-Agent': 'Mozilla/5.0 EasyTunnel/1.0'
                })
                with urllib.request.urlopen(req, timeout=5) as resp:
                    if resp_type == 'text':
                        ip = resp.read().decode('utf-8').strip()
                    else:
                        data = json.loads(resp.read().decode('utf-8'))
                        ip = data.get('ip', '')
                    
                    if self._validate_ip(ip):
                        logger.info(f"获取公网IP成功: {ip} (来源: {url})")
                        return ip
            except Exception as e:
                logger.warning(f"从 {url} 获取IP失败: {e}")
                continue
        
        logger.error("所有IP查询API均失败")
        return None
    
    def _validate_ip(self, ip):
        """验证IP地址格式"""
        try:
            parts = ip.split('.')
            if len(parts) != 4:
                return False
            for part in parts:
                num = int(part)
                if num < 0 or num > 255:
                    return False
            return True
        except:
            return False
    
    def _load_history(self):
        """加载历史记录"""
        try:
            if os.path.exists(self.history_file):
                with open(self.history_file, 'r', encoding='utf-8') as f:
                    self.history = json.load(f)
                if self.history:
                    self.current_ip = self.history[-1].get('ip')
                    self.previous_ip = self.history[-2].get('ip') if len(self.history) > 1 else None
        except Exception as e:
            logger.error(f"加载历史记录失败: {e}")
            self.history = []
    
    def _save_history(self):
        """保存历史记录"""
        try:
            with open(self.history_file, 'w', encoding='utf-8') as f:
                json.dump(self.history[-100:], f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"保存历史记录失败: {e}")
    
    def _add_history(self, ip, changed=False):
        """添加历史记录"""
        record = {
            'time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'ip': ip,
            'changed': changed
        }
        self.history.append(record)
        self._save_history()
    
    def _monitor_loop(self):
        """监控循环"""
        logger.info(f"IP监控已启动，检查间隔: {self.interval}秒")
        
        while not self._stop_event.is_set():
            try:
                new_ip = self.get_public_ip()
                
                if new_ip:
                    if self.current_ip != new_ip:
                        self.previous_ip = self.current_ip
                        self.current_ip = new_ip
                        changed = self.previous_ip is not None
                        self._add_history(new_ip, changed)
                        
                        if changed and self.on_ip_change:
                            try:
                                self.on_ip_change(self.previous_ip, new_ip)
                            except Exception as e:
                                logger.error(f"IP变化回调执行失败: {e}")
                    
                    if self.on_ip_check:
                        try:
                            self.on_ip_check(new_ip, self.previous_ip)
                        except Exception as e:
                            logger.error(f"IP检查回调执行失败: {e}")
                
            except Exception as e:
                logger.error(f"IP监控异常: {e}")
            
            self._stop_event.wait(self.interval)
        
        logger.info("IP监控已停止")
    
    def start(self):
        """启动监控"""
        if self._running:
            return False
        
        self._load_history()
        self._running = True
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._thread.start()
        return True
    
    def stop(self):
        """停止监控"""
        if not self._running:
            return False
        
        self._running = False
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=5)
        return True
    
    def is_running(self):
        """检查是否运行中"""
        return self._running
    
    def get_current_ip(self):
        """获取当前IP"""
        return self.current_ip
    
    def get_previous_ip(self):
        """获取上一个IP"""
        return self.previous_ip
    
    def get_history(self):
        """获取历史记录"""
        return self.history.copy()
    
    def check_now(self):
        """立即检查一次IP"""
        new_ip = self.get_public_ip()
        if new_ip and self.current_ip != new_ip:
            old_ip = self.current_ip
            self.previous_ip = old_ip
            self.current_ip = new_ip
            changed = old_ip is not None
            self._add_history(new_ip, changed)
            if changed and self.on_ip_change:
                try:
                    self.on_ip_change(old_ip, new_ip)
                except Exception as e:
                    logger.error(f"IP变化回调执行失败: {e}")
        return new_ip
