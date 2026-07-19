#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DDNS 动态域名解析客户端
支持:
- 阿里云 DNS
- 腾讯云 DNSPod
- Cloudflare DNS
"""

import urllib.request
import urllib.parse
import urllib.error
import json
import hmac
import hashlib
import base64
import time
import logging
from datetime import datetime

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class DDNSBase:
    """DDNS基类"""
    
    def __init__(self):
        self.last_ip = None
        self.last_update_time = None
    
    def update_record(self, domain, subdomain, ip, record_type='A'):
        """更新DNS记录"""
        raise NotImplementedError
    
    def get_record(self, domain, subdomain, record_type='A'):
        """获取DNS记录"""
        raise NotImplementedError


class AliyunDDNS(DDNSBase):
    """阿里云DDNS客户端"""
    
    def __init__(self, access_key_id, access_key_secret):
        super().__init__()
        self.access_key_id = access_key_id
        self.access_key_secret = access_key_secret
        self.endpoint = 'https://alidns.aliyuncs.com'
    
    def _sign(self, params):
        """阿里云API签名"""
        sorted_params = sorted(params.items())
        query_string = urllib.parse.urlencode(sorted_params)
        
        string_to_sign = 'GET&%2F&' + urllib.parse.quote(query_string, safe='')
        
        key = (self.access_key_secret + '&').encode('utf-8')
        msg = string_to_sign.encode('utf-8')
        h = hmac.new(key, msg, hashlib.sha1)
        signature = base64.b64encode(h.digest()).decode('utf-8')
        
        return signature
    
    def _request(self, action, params=None):
        """发送API请求"""
        if params is None:
            params = {}
        
        public_params = {
            'Action': action,
            'Format': 'json',
            'Version': '2015-01-09',
            'AccessKeyId': self.access_key_id,
            'SignatureMethod': 'HMAC-SHA1',
            'Timestamp': datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ'),
            'SignatureVersion': '1.0',
            'SignatureNonce': str(int(time.time() * 1000)),
        }
        
        all_params = {**public_params, **params}
        signature = self._sign(all_params)
        all_params['Signature'] = signature
        
        url = self.endpoint + '/?' + urllib.parse.urlencode(all_params)
        
        try:
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            error_body = e.read().decode('utf-8')
            logger.error(f"阿里云API错误: {e.code} - {error_body}")
            return None
        except Exception as e:
            logger.error(f"阿里云API请求失败: {e}")
            return None
    
    def get_record(self, domain, subdomain, record_type='A'):
        """获取DNS记录"""
        params = {
            'DomainName': domain,
            'KeyWord': f"{subdomain}.{domain}",
            'SearchMode': 'exact',
            'Type': record_type,
        }
        
        result = self._request('DescribeDomainRecords', params)
        if result and 'DomainRecords' in result:
            records = result['DomainRecords'].get('Record', [])
            if records:
                return records[0]
        return None
    
    def update_record(self, domain, subdomain, ip, record_type='A'):
        """更新DNS记录"""
        record = self.get_record(domain, subdomain, record_type)
        
        if record:
            if record.get('Value') == ip:
                logger.info(f"DNS记录无需更新: {subdomain}.{domain} -> {ip}")
                return True
            
            params = {
                'RecordId': record['RecordId'],
                'RR': subdomain,
                'Type': record_type,
                'Value': ip,
            }
            
            result = self._request('UpdateDomainRecord', params)
            if result and 'RecordId' in result:
                self.last_ip = ip
                self.last_update_time = datetime.now()
                logger.info(f"DNS记录更新成功: {subdomain}.{domain} -> {ip}")
                return True
        else:
            params = {
                'DomainName': domain,
                'RR': subdomain,
                'Type': record_type,
                'Value': ip,
            }
            
            result = self._request('AddDomainRecord', params)
            if result and 'RecordId' in result:
                self.last_ip = ip
                self.last_update_time = datetime.now()
                logger.info(f"DNS记录添加成功: {subdomain}.{domain} -> {ip}")
                return True
        
        return False


class TencentDDNS(DDNSBase):
    """腾讯云DNSPod DDNS客户端"""
    
    def __init__(self, secret_id, secret_key):
        super().__init__()
        self.secret_id = secret_id
        self.secret_key = secret_key
        self.endpoint = 'dnspod.tencentcloudapi.com'
        self.service = 'dnspod'
        self.version = '2021-03-23'
    
    def _sign(self, timestamp, payload):
        """腾讯云API签名 v3"""
        date = datetime.utcfromtimestamp(timestamp).strftime('%Y-%m-%d')
        
        def _hmac(key, msg):
            return hmac.new(key, msg.encode('utf-8'), hashlib.sha256).digest()
        
        secret_date = _hmac(self.secret_key.encode('utf-8'), date)
        secret_service = _hmac(secret_date, self.service)
        secret_signing = _hmac(secret_service, 'tc3_request')
        
        http_request_method = 'POST'
        canonical_uri = '/'
        canonical_querystring = ''
        canonical_headers = 'content-type:application/json; charset=utf-8\n' + f'host:{self.endpoint}\n'
        signed_headers = 'content-type;host'
        
        payload_hash = hashlib.sha256(payload.encode('utf-8')).hexdigest()
        
        canonical_request = f"{http_request_method}\n{canonical_uri}\n{canonical_querystring}\n{canonical_headers}\n{signed_headers}\n{payload_hash}"
        
        credential_scope = f"{date}/{self.service}/tc3_request"
        string_to_sign = f"TC3-HMAC-SHA256\n{timestamp}\n{credential_scope}\n{hashlib.sha256(canonical_request.encode('utf-8')).hexdigest()}"
        
        signature = hmac.new(secret_signing, string_to_sign.encode('utf-8'), hashlib.sha256).hexdigest()
        
        return signature, credential_scope, signed_headers
    
    def _request(self, action, payload):
        """发送API请求"""
        timestamp = int(time.time())
        signature, credential_scope, signed_headers = self._sign(timestamp, json.dumps(payload))
        
        authorization = f"TC3-HMAC-SHA256 Credential={self.secret_id}/{credential_scope}, SignedHeaders={signed_headers}, Signature={signature}"
        
        url = f"https://{self.endpoint}/"
        headers = {
            'Content-Type': 'application/json; charset=utf-8',
            'Host': self.endpoint,
            'X-TC-Action': action,
            'X-TC-Timestamp': str(timestamp),
            'X-TC-Version': self.version,
            'Authorization': authorization,
        }
        
        try:
            req = urllib.request.Request(url, data=json.dumps(payload).encode('utf-8'), headers=headers, method='POST')
            with urllib.request.urlopen(req, timeout=10) as resp:
                result = json.loads(resp.read().decode('utf-8'))
                return result.get('Response', {})
        except urllib.error.HTTPError as e:
            error_body = e.read().decode('utf-8')
            logger.error(f"腾讯云API错误: {e.code} - {error_body}")
            return None
        except Exception as e:
            logger.error(f"腾讯云API请求失败: {e}")
            return None
    
    def get_record(self, domain, subdomain, record_type='A'):
        """获取DNS记录"""
        payload = {
            'Domain': domain,
            'Subdomain': subdomain,
            'RecordType': record_type,
            'Limit': 1,
        }
        
        result = self._request('DescribeRecordList', payload)
        if result and 'RecordList' in result:
            records = result['RecordList']
            if records:
                return records[0]
        return None
    
    def update_record(self, domain, subdomain, ip, record_type='A'):
        """更新DNS记录"""
        record = self.get_record(domain, subdomain, record_type)
        
        if record:
            if record.get('Value') == ip:
                logger.info(f"DNS记录无需更新: {subdomain}.{domain} -> {ip}")
                return True
            
            payload = {
                'Domain': domain,
                'RecordId': record['RecordId'],
                'SubDomain': subdomain,
                'RecordType': record_type,
                'RecordLine': '默认',
                'Value': ip,
            }
            
            result = self._request('ModifyRecord', payload)
            if result and 'RecordId' in result:
                self.last_ip = ip
                self.last_update_time = datetime.now()
                logger.info(f"DNS记录更新成功: {subdomain}.{domain} -> {ip}")
                return True
        else:
            payload = {
                'Domain': domain,
                'SubDomain': subdomain,
                'RecordType': record_type,
                'RecordLine': '默认',
                'Value': ip,
            }
            
            result = self._request('CreateRecord', payload)
            if result and 'RecordId' in result:
                self.last_ip = ip
                self.last_update_time = datetime.now()
                logger.info(f"DNS记录添加成功: {subdomain}.{domain} -> {ip}")
                return True
        
        return False


class CloudflareDDNS(DDNSBase):
    """Cloudflare DDNS客户端"""
    
    def __init__(self, api_token, zone_id=None):
        super().__init__()
        self.api_token = api_token
        self.zone_id = zone_id
        self.base_url = 'https://api.cloudflare.com/client/v4'
    
    def _request(self, method, path, data=None):
        """发送API请求"""
        url = self.base_url + path
        headers = {
            'Authorization': f'Bearer {self.api_token}',
            'Content-Type': 'application/json',
        }
        
        try:
            if data:
                body = json.dumps(data).encode('utf-8')
            else:
                body = None
            
            req = urllib.request.Request(url, data=body, headers=headers, method=method)
            with urllib.request.urlopen(req, timeout=10) as resp:
                result = json.loads(resp.read().decode('utf-8'))
                return result
        except urllib.error.HTTPError as e:
            error_body = e.read().decode('utf-8')
            logger.error(f"Cloudflare API错误: {e.code} - {error_body}")
            return None
        except Exception as e:
            logger.error(f"Cloudflare API请求失败: {e}")
            return None
    
    def get_zone_id(self, domain):
        """获取区域ID"""
        if self.zone_id:
            return self.zone_id
        
        result = self._request('GET', f'/zones?name={domain}')
        if result and result.get('success') and result.get('result'):
            self.zone_id = result['result'][0]['id']
            return self.zone_id
        return None
    
    def get_record(self, domain, subdomain, record_type='A'):
        """获取DNS记录"""
        zone_id = self.get_zone_id(domain)
        if not zone_id:
            return None
        
        full_name = f"{subdomain}.{domain}"
        result = self._request('GET', f'/zones/{zone_id}/dns_records?type={record_type}&name={full_name}')
        
        if result and result.get('success') and result.get('result'):
            return result['result'][0]
        return None
    
    def update_record(self, domain, subdomain, ip, record_type='A'):
        """更新DNS记录"""
        zone_id = self.get_zone_id(domain)
        if not zone_id:
            return False
        
        record = self.get_record(domain, subdomain, record_type)
        
        if record:
            if record.get('content') == ip:
                logger.info(f"DNS记录无需更新: {subdomain}.{domain} -> {ip}")
                return True
            
            record_id = record['id']
            data = {
                'type': record_type,
                'name': subdomain,
                'content': ip,
                'ttl': 1,
                'proxied': False,
            }
            
            result = self._request('PUT', f'/zones/{zone_id}/dns_records/{record_id}', data)
            if result and result.get('success'):
                self.last_ip = ip
                self.last_update_time = datetime.now()
                logger.info(f"DNS记录更新成功: {subdomain}.{domain} -> {ip}")
                return True
        else:
            data = {
                'type': record_type,
                'name': subdomain,
                'content': ip,
                'ttl': 1,
                'proxied': False,
            }
            
            result = self._request('POST', f'/zones/{zone_id}/dns_records', data)
            if result and result.get('success'):
                self.last_ip = ip
                self.last_update_time = datetime.now()
                logger.info(f"DNS记录添加成功: {subdomain}.{domain} -> {ip}")
                return True
        
        return False


class DDNSClient:
    """DDNS客户端管理器"""
    
    PROVIDERS = {
        'aliyun': '阿里云DNS',
        'tencent': '腾讯云DNSPod',
        'cloudflare': 'Cloudflare DNS',
    }
    
    def __init__(self, provider='aliyun', **kwargs):
        self.provider = provider
        self.client = None
        self.domain = kwargs.get('domain', '')
        self.subdomain = kwargs.get('subdomain', '')
        
        if provider == 'aliyun':
            self.client = AliyunDDNS(
                kwargs.get('access_key_id', ''),
                kwargs.get('access_key_secret', '')
            )
        elif provider == 'tencent':
            self.client = TencentDDNS(
                kwargs.get('secret_id', ''),
                kwargs.get('secret_key', '')
            )
        elif provider == 'cloudflare':
            self.client = CloudflareDDNS(
                kwargs.get('api_token', ''),
                kwargs.get('zone_id', None)
            )
    
    def update(self, ip):
        """更新DNS记录"""
        if not self.client or not self.domain or not self.subdomain:
            return False
        return self.client.update_record(self.domain, self.subdomain, ip)
    
    def get_current_record(self):
        """获取当前DNS记录"""
        if not self.client or not self.domain or not self.subdomain:
            return None
        return self.client.get_record(self.domain, self.subdomain)
