#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
版本检测和自动升级模块
从 GitHub 获取最新版本信息，支持版本比较和更新提示
"""

import urllib.request
import urllib.error
import json
import re
import os
import sys
import logging
import webbrowser
import threading

logger = logging.getLogger(__name__)

DEFAULT_VERSION_URL = "https://raw.githubusercontent.com/ssmhdssmhd/easytunnel/main/version.json"


def parse_version(version_str):
    """解析版本号为元组，用于比较"""
    try:
        parts = re.findall(r'\d+', version_str)
        return tuple(int(p) for p in parts[:3])
    except:
        return (0, 0, 0)


def compare_versions(v1, v2):
    """比较两个版本号
    返回: -1 (v1<v2), 0 (v1==v2), 1 (v1>v2)
    """
    ver1 = parse_version(v1)
    ver2 = parse_version(v2)
    
    if ver1 < ver2:
        return -1
    elif ver1 > ver2:
        return 1
    return 0


class VersionChecker:
    """版本检测器"""
    
    def __init__(self, current_version, version_url=None):
        self.current_version = current_version
        self.version_url = version_url or DEFAULT_VERSION_URL
        self.latest_info = None
        self.last_check_time = None
        self.check_error = None
    
    def check_update(self, timeout=10):
        """检查更新，返回最新版本信息字典或None"""
        try:
            req = urllib.request.Request(
                self.version_url,
                headers={
                    'User-Agent': 'EasyTunnel-Updater/1.0',
                    'Accept': 'application/json',
                }
            )
            
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read().decode('utf-8')
                info = json.loads(data)
                self.latest_info = info
                self.last_check_time = __import__('time').time()
                self.check_error = None
                return info
                
        except urllib.error.URLError as e:
            self.check_error = f"网络错误: {e.reason}"
            logger.error(f"版本检查失败: {self.check_error}")
            return None
        except json.JSONDecodeError as e:
            self.check_error = f"数据解析错误: {e}"
            logger.error(f"版本数据解析失败: {e}")
            return None
        except Exception as e:
            self.check_error = f"未知错误: {e}"
            logger.error(f"版本检查异常: {e}")
            return None
    
    def has_new_version(self):
        """是否有新版本"""
        if not self.latest_info:
            return False
        
        latest_ver = self.latest_info.get('latest_version', '0.0.0')
        return compare_versions(self.current_version, latest_ver) < 0
    
    def get_latest_version(self):
        """获取最新版本号"""
        if self.latest_info:
            return self.latest_info.get('latest_version', '未知')
        return '未知'
    
    def get_release_date(self):
        """获取发布日期"""
        if self.latest_info:
            return self.latest_info.get('release_date', '未知')
        return '未知'
    
    def get_developer(self):
        """获取开发者信息"""
        if self.latest_info:
            return self.latest_info.get('developer', '未知')
        return '未知'
    
    def get_changelog(self):
        """获取更新日志列表"""
        if self.latest_info:
            return self.latest_info.get('changelog', [])
        return []
    
    def get_download_url(self):
        """获取下载页面地址"""
        if self.latest_info:
            return self.latest_info.get('download_url', '')
        return ''
    
    def get_file_download_url(self, platform=None):
        """获取指定平台的文件下载地址"""
        if not self.latest_info:
            return ''
        
        files = self.latest_info.get('files', {})
        
        if not platform:
            if sys.platform.startswith('win'):
                platform = 'windows_exe'
            elif sys.platform.startswith('linux'):
                platform = 'linux'
            else:
                platform = 'windows_exe'
        
        file_info = files.get(platform, {})
        return file_info.get('url', '')
    
    def open_download_page(self):
        """在浏览器中打开下载页面"""
        url = self.get_download_url()
        if url:
            try:
                webbrowser.open(url)
                return True
            except Exception as e:
                logger.error(f"打开下载页面失败: {e}")
                return False
        return False
    
    def open_developer_page(self):
        """打开开发者主页"""
        if self.latest_info:
            url = self.latest_info.get('developer_url', '')
            if url:
                try:
                    webbrowser.open(url)
                    return True
                except:
                    pass
        return False
    
    def open_project_page(self):
        """打开项目主页"""
        if self.latest_info:
            url = self.latest_info.get('project_url', '')
            if url:
                try:
                    webbrowser.open(url)
                    return True
                except:
                    pass
        return False


def check_update_async(current_version, callback, version_url=None):
    """异步检查更新，完成后调用 callback(latest_info, error)"""
    
    def _worker():
        checker = VersionChecker(current_version, version_url)
        info = checker.check_update()
        error = checker.check_error
        
        if callback:
            try:
                callback(checker, info, error)
            except Exception as e:
                logger.error(f"回调执行失败: {e}")
    
    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return t


def get_current_version():
    """获取当前版本号（从main模块导入或从文件读取）"""
    try:
        from main import __version__
        return __version__
    except:
        pass
    
    try:
        version_file = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            'version.json'
        )
        if getattr(sys, 'frozen', False):
            if hasattr(sys, '_MEIPASS'):
                version_file = os.path.join(sys._MEIPASS, 'version.json')
            else:
                version_file = os.path.join(os.path.dirname(sys.executable), 'version.json')
        
        if os.path.exists(version_file):
            with open(version_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data.get('latest_version', '1.0.0')
    except:
        pass
    
    return '1.0.0'
