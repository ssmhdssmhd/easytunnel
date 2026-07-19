#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EasyTunnel - 简易内网穿透工具
支持UPnP自动端口映射和TCP隧道转发
"""

import socket
import threading
import time
import struct
import logging
import urllib.request
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class PortMapper:
    """UPnP 端口映射器"""
    
    def __init__(self):
        self.gateway = None
        self.control_url = None
        self.service_type = None
    
    def discover_gateway(self, timeout=3):
        """发现网关设备"""
        try:
            ssdp_addr = '239.255.255.250'
            ssdp_port = 1900
            
            msg = (
                'M-SEARCH * HTTP/1.1\r\n'
                'HOST: 239.255.255.250:1900\r\n'
                'MAN: "ssdp:discover"\r\n'
                'MX: 3\r\n'
                'ST: urn:schemas-upnp-org:service:WANIPConnection:1\r\n'
                '\r\n'
            )
            
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(timeout)
            
            for _ in range(3):
                sock.sendto(msg.encode(), (ssdp_addr, ssdp_port))
                try:
                    data, addr = sock.recvfrom(4096)
                    response = data.decode('utf-8', errors='ignore')
                    
                    location = None
                    for line in response.split('\r\n'):
                        if line.lower().startswith('location:'):
                            location = line.split(':', 1)[1].strip()
                            break
                    
                    if location:
                        self.gateway = addr[0]
                        if self._parse_service_desc(location):
                            sock.close()
                            return True
                except socket.timeout:
                    continue
            
            sock.close()
            return False
        except Exception as e:
            logger.error(f"发现网关失败: {e}")
            return False
    
    def _parse_service_desc(self, url):
        """解析服务描述，获取控制URL"""
        try:
            import urllib.request
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=5) as resp:
                xml_data = resp.read().decode('utf-8', errors='ignore')
            
            import re
            
            control_match = re.search(r'<controlURL>(.*?)</controlURL>', xml_data, re.IGNORECASE)
            service_match = re.search(r'<serviceType>(.*?)</serviceType>', xml_data, re.IGNORECASE)
            
            if control_match and service_match:
                path = control_match.group(1).strip()
                parsed = urllib.parse.urlparse(url)
                self.control_url = f"http://{parsed.hostname}:{parsed.port or 80}{path}"
                self.service_type = service_match.group(1).strip()
                return True
            
            return False
        except Exception as e:
            logger.error(f"解析服务描述失败: {e}")
            return False
    
    def _send_soap_action(self, action, args):
        """发送SOAP请求"""
        try:
            body = f'<?xml version="1.0"?>\r\n'
            body += f'<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">\r\n'
            body += f'<s:Body>\r\n'
            body += f'<u:{action} xmlns:u="{self.service_type}">\r\n'
            for k, v in args.items():
                body += f'<{k}>{v}</{k}>\r\n'
            body += f'</u:{action}>\r\n'
            body += f'</s:Body>\r\n'
            body += f'</s:Envelope>\r\n'
            
            req = urllib.request.Request(
                self.control_url,
                data=body.encode('utf-8'),
                headers={
                    'Content-Type': 'text/xml; charset="utf-8"',
                    'SOAPAction': f'"{self.service_type}#{action}"',
                }
            )
            
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.read().decode('utf-8', errors='ignore'), resp.getcode()
        except urllib.error.HTTPError as e:
            return e.read().decode('utf-8', errors='ignore'), e.code
        except Exception as e:
            logger.error(f"SOAP请求失败: {e}")
            return None, 0
    
    def add_port_mapping(self, external_port, internal_port, protocol='TCP', description='EasyTunnel', lease_duration=0):
        """添加端口映射"""
        try:
            local_ip = self._get_local_ip()
            
            args = {
                'NewRemoteHost': '',
                'NewExternalPort': external_port,
                'NewProtocol': protocol,
                'NewInternalPort': internal_port,
                'NewInternalClient': local_ip,
                'NewEnabled': 1,
                'NewPortMappingDescription': description,
                'NewLeaseDuration': lease_duration,
            }
            
            response, code = self._send_soap_action('AddPortMapping', args)
            return code == 200
        except Exception as e:
            logger.error(f"添加端口映射失败: {e}")
            return False
    
    def delete_port_mapping(self, external_port, protocol='TCP'):
        """删除端口映射"""
        try:
            args = {
                'NewRemoteHost': '',
                'NewExternalPort': external_port,
                'NewProtocol': protocol,
            }
            
            response, code = self._send_soap_action('DeletePortMapping', args)
            return code == 200
        except Exception as e:
            logger.error(f"删除端口映射失败: {e}")
            return False
    
    def get_external_ip(self):
        """获取公网IP"""
        try:
            response, code = self._send_soap_action('GetExternalIPAddress', {})
            if code == 200 and response:
                import re
                match = re.search(r'<NewExternalIPAddress>(.*?)</NewExternalIPAddress>', response, re.IGNORECASE)
                if match:
                    return match.group(1).strip()
            
            try:
                req = urllib.request.Request('https://api.ipify.org')
                with urllib.request.urlopen(req, timeout=5) as resp:
                    return resp.read().decode().strip()
            except:
                pass
            
            return None
        except Exception as e:
            logger.error(f"获取公网IP失败: {e}")
            return None
    
    def _get_local_ip(self):
        """获取本机内网IP"""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(('8.8.8.8', 80))
            local_ip = s.getsockname()[0]
            s.close()
            return local_ip
        except:
            try:
                return socket.gethostbyname(socket.gethostname())
            except:
                return '127.0.0.1'
    
    def get_mappings(self):
        """获取当前映射列表（简化版）"""
        mappings = []
        index = 0
        while index < 100:
            try:
                args = {
                    'NewPortMappingIndex': index,
                }
                response, code = self._send_soap_action('GetGenericPortMappingEntry', args)
                if code != 200 or not response:
                    break
                
                import re
                external_port = re.search(r'<NewExternalPort>(.*?)</NewExternalPort>', response, re.IGNORECASE)
                internal_port = re.search(r'<NewInternalPort>(.*?)</NewInternalPort>', response, re.IGNORECASE)
                protocol = re.search(r'<NewProtocol>(.*?)</NewProtocol>', response, re.IGNORECASE)
                client = re.search(r'<NewInternalClient>(.*?)</NewInternalClient>', response, re.IGNORECASE)
                desc = re.search(r'<NewPortMappingDescription>(.*?)</NewPortMappingDescription>', response, re.IGNORECASE)
                enabled = re.search(r'<NewEnabled>(.*?)</NewEnabled>', response, re.IGNORECASE)
                
                if external_port:
                    mappings.append({
                        'external_port': int(external_port.group(1)),
                        'internal_port': int(internal_port.group(1)) if internal_port else 0,
                        'protocol': protocol.group(1) if protocol else 'TCP',
                        'client': client.group(1) if client else '',
                        'description': desc.group(1) if desc else '',
                        'enabled': enabled.group(1) == '1' if enabled else False,
                    })
                index += 1
            except:
                break
        return mappings
