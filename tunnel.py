#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TCP隧道转发模块 - 简化可靠版
支持反向连接模式（内网客户端连接公网服务器）
"""

import socket
import threading
import time
import logging
import select
import struct

logger = logging.getLogger(__name__)

BUFFER_SIZE = 65536
HEARTBEAT_INTERVAL = 10
HEARTBEAT_MAGIC = 0xDEADBEEF


def _pipe_sockets(sock_a, sock_b, stop_event=None):
    """双向管道转发数据"""
    try:
        while True:
            if stop_event and stop_event.is_set():
                break
            
            readable, _, errors = select.select([sock_a, sock_b], [], [sock_a, sock_b], 1)
            
            if errors:
                break
            
            for s in readable:
                try:
                    data = s.recv(BUFFER_SIZE)
                    if not data:
                        return
                    
                    if s is sock_a:
                        sock_b.sendall(data)
                    else:
                        sock_a.sendall(data)
                except:
                    return
    except:
        pass
    finally:
        try:
            sock_a.close()
        except:
            pass
        try:
            sock_b.close()
        except:
            pass


class TunnelServer:
    """隧道服务端（运行在公网服务器）"""
    
    def __init__(self, listen_port=9000, external_port=8080):
        self.listen_port = listen_port
        self.external_port = external_port
        self.running = False
        self.tunnel_sock = None
        self.external_sock = None
        self.tunnel_conn = None
        self.tunnel_lock = threading.Lock()
        self.session_lock = threading.Lock()
        self.sessions = {}
        self.session_id_counter = 0
    
    def start(self):
        """启动服务端"""
        try:
            self.tunnel_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.tunnel_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.tunnel_sock.bind(('0.0.0.0', self.listen_port))
            self.tunnel_sock.listen(5)
            
            self.external_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.external_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.external_sock.bind(('0.0.0.0', self.external_port))
            self.external_sock.listen(50)
            
            self.running = True
            
            t1 = threading.Thread(target=self._tunnel_accept_loop, daemon=True)
            t1.start()
            
            t2 = threading.Thread(target=self._external_accept_loop, daemon=True)
            t2.start()
            
            logger.info(f"隧道服务端启动: 隧道端口={self.listen_port}, 外部端口={self.external_port}")
            return True
        except Exception as e:
            logger.error(f"隧道服务端启动失败: {e}")
            return False
    
    def stop(self):
        """停止服务端"""
        self.running = False
        try:
            if self.tunnel_sock:
                self.tunnel_sock.close()
        except:
            pass
        try:
            if self.external_sock:
                self.external_sock.close()
        except:
            pass
        with self.tunnel_lock:
            if self.tunnel_conn:
                try:
                    self.tunnel_conn.close()
                except:
                    pass
                self.tunnel_conn = None
    
    def _tunnel_accept_loop(self):
        """接受隧道客户端连接"""
        while self.running:
            try:
                self.tunnel_sock.settimeout(1)
                try:
                    conn, addr = self.tunnel_sock.accept()
                except socket.timeout:
                    continue
                
                logger.info(f"隧道客户端连接: {addr}")
                
                with self.tunnel_lock:
                    if self.tunnel_conn:
                        try:
                            self.tunnel_conn.close()
                        except:
                            pass
                    self.tunnel_conn = conn
                
                t = threading.Thread(
                    target=self._tunnel_read_loop,
                    args=(conn,),
                    daemon=True
                )
                t.start()
                
            except Exception as e:
                if self.running:
                    logger.error(f"隧道接受连接错误: {e}")
                break
    
    def _tunnel_read_loop(self, conn):
        """从隧道连接读取数据，分发给各个会话"""
        try:
            conn.settimeout(HEARTBEAT_INTERVAL * 3)
            buf = b''
            
            while self.running:
                try:
                    data = conn.recv(BUFFER_SIZE)
                    if not data:
                        break
                    
                    buf += data
                    
                    while len(buf) >= 8:
                        magic, session_id = struct.unpack('>II', buf[:8])
                        
                        if magic == HEARTBEAT_MAGIC:
                            buf = buf[8:]
                            try:
                                conn.sendall(struct.pack('>II', HEARTBEAT_MAGIC, 0))
                            except:
                                return
                            continue
                        
                        if len(buf) < 12:
                            break
                        
                        length = struct.unpack('>I', buf[8:12])[0]
                        
                        if len(buf) < 12 + length:
                            break
                        
                        payload = buf[12:12 + length]
                        buf = buf[12 + length:]
                        
                        if session_id in self.sessions:
                            client_sock = self.sessions[session_id]
                            try:
                                client_sock.sendall(payload)
                            except:
                                self._close_session(session_id)
                
                except socket.timeout:
                    try:
                        conn.sendall(struct.pack('>II', HEARTBEAT_MAGIC, 0))
                    except:
                        break
                except:
                    break
        except:
            pass
        finally:
            with self.tunnel_lock:
                if self.tunnel_conn is conn:
                    self.tunnel_conn = None
            try:
                conn.close()
            except:
                pass
            logger.info("隧道连接断开")
    
    def _external_accept_loop(self):
        """接受外部访问请求"""
        while self.running:
            try:
                self.external_sock.settimeout(1)
                try:
                    client_conn, client_addr = self.external_sock.accept()
                except socket.timeout:
                    continue
                
                logger.info(f"外部请求: {client_addr}")
                
                with self.tunnel_lock:
                    tunnel_conn = self.tunnel_conn
                    if not tunnel_conn:
                        logger.warning("无隧道连接，拒绝请求")
                        client_conn.close()
                        continue
                
                self.session_id_counter += 1
                session_id = self.session_id_counter
                
                with self.session_lock:
                    self.sessions[session_id] = client_conn
                
                try:
                    header = struct.pack('>III', 0, session_id, 0)
                    with self.tunnel_lock:
                        if self.tunnel_conn:
                            self.tunnel_conn.sendall(header)
                except:
                    self._close_session(session_id)
                    continue
                
                t = threading.Thread(
                    target=self._client_read_loop,
                    args=(client_conn, session_id),
                    daemon=True
                )
                t.start()
                
            except Exception as e:
                if self.running:
                    logger.error(f"外部接受错误: {e}")
                break
    
    def _client_read_loop(self, client_conn, session_id):
        """从外部客户端读取数据，发送到隧道"""
        try:
            while self.running:
                try:
                    data = client_conn.recv(BUFFER_SIZE)
                    if not data:
                        break
                    
                    with self.tunnel_lock:
                        if self.tunnel_conn:
                            header = struct.pack('>III', 0, session_id, len(data))
                            try:
                                self.tunnel_conn.sendall(header + data)
                            except:
                                break
                except:
                    break
        except:
            pass
        finally:
            self._close_session(session_id)
    
    def _close_session(self, session_id):
        """关闭会话"""
        with self.session_lock:
            if session_id in self.sessions:
                try:
                    self.sessions[session_id].close()
                except:
                    pass
                del self.sessions[session_id]
        
        try:
            with self.tunnel_lock:
                if self.tunnel_conn:
                    header = struct.pack('>III', 1, session_id, 0)
                    self.tunnel_conn.sendall(header)
        except:
            pass


class TunnelClient:
    """隧道客户端（运行在内网机器）"""
    
    def __init__(self, server_host, server_port, local_host='127.0.0.1', local_port=8080):
        self.server_host = server_host
        self.server_port = server_port
        self.local_host = local_host
        self.local_port = local_port
        self.running = False
        self.server_conn = None
        self.reconnect_delay = 3
        self.sessions = {}
        self.session_lock = threading.Lock()
        self.on_status_change = None
    
    def _set_status(self, status):
        if self.on_status_change:
            try:
                self.on_status_change(status)
            except:
                pass
    
    def start(self):
        """启动客户端"""
        self.running = True
        t = threading.Thread(target=self._connect_loop, daemon=True)
        t.start()
        return True
    
    def stop(self):
        """停止客户端"""
        self.running = False
        try:
            if self.server_conn:
                self.server_conn.close()
        except:
            pass
    
    def _connect_loop(self):
        """连接循环"""
        while self.running:
            try:
                self._set_status(f"连接中 {self.server_host}:{self.server_port}...")
                logger.info(f"连接隧道服务器 {self.server_host}:{self.server_port}")
                
                conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                conn.settimeout(10)
                conn.connect((self.server_host, self.server_port))
                conn.settimeout(None)
                
                self.server_conn = conn
                
                self._set_status("隧道已连接")
                logger.info("隧道连接成功")
                
                heartbeat_thread = threading.Thread(target=self._heartbeat_loop, daemon=True)
                heartbeat_thread.start()
                
                self._read_loop(conn)
                
            except Exception as e:
                self._set_status(f"连接失败: {e}")
                logger.error(f"隧道连接失败: {e}")
            
            finally:
                self._cleanup_sessions()
                try:
                    if self.server_conn:
                        self.server_conn.close()
                except:
                    pass
                self.server_conn = None
                
                if self.running:
                    self._set_status(f"断开，{self.reconnect_delay}s后重连...")
                    logger.info(f"{self.reconnect_delay}秒后重连")
                    for _ in range(int(self.reconnect_delay * 10)):
                        if not self.running:
                            break
                        time.sleep(0.1)
    
    def _heartbeat_loop(self):
        """心跳循环"""
        while self.running and self.server_conn:
            try:
                time.sleep(HEARTBEAT_INTERVAL)
                if self.server_conn:
                    self.server_conn.sendall(struct.pack('>II', HEARTBEAT_MAGIC, 0))
            except:
                break
    
    def _read_loop(self, conn):
        """从服务端读取数据"""
        try:
            buf = b''
            
            while self.running and self.server_conn:
                try:
                    data = conn.recv(BUFFER_SIZE)
                    if not data:
                        break
                    
                    buf += data
                    
                    while len(buf) >= 8:
                        magic, session_id = struct.unpack('>II', buf[:8])
                        
                        if magic == HEARTBEAT_MAGIC:
                            buf = buf[8:]
                            continue
                        
                        if len(buf) < 12:
                            break
                        
                        length = struct.unpack('>I', buf[8:12])[0]
                        
                        if len(buf) < 12 + length:
                            break
                        
                        payload = buf[12:12 + length]
                        buf = buf[12 + length:]
                        
                        if magic == 0:
                            if session_id not in self.sessions:
                                self._open_session(session_id, payload)
                            else:
                                self._send_to_local(session_id, payload)
                        elif magic == 1:
                            self._close_session(session_id)
                
                except:
                    break
        except:
            pass
    
    def _open_session(self, session_id, initial_data=None):
        """打开新会话，连接到本地服务"""
        try:
            local_conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            local_conn.settimeout(10)
            local_conn.connect((self.local_host, self.local_port))
            local_conn.settimeout(None)
            
            with self.session_lock:
                self.sessions[session_id] = local_conn
            
            if initial_data:
                try:
                    local_conn.sendall(initial_data)
                except:
                    self._close_session(session_id)
                    return
            
            t = threading.Thread(
                target=self._local_read_loop,
                args=(local_conn, session_id),
                daemon=True
            )
            t.start()
            
        except Exception as e:
            logger.error(f"连接本地服务失败: {e}")
            self._close_session(session_id)
    
    def _send_to_local(self, session_id, data):
        """发送数据到本地服务"""
        with self.session_lock:
            if session_id in self.sessions:
                try:
                    self.sessions[session_id].sendall(data)
                except:
                    self._close_session(session_id)
    
    def _local_read_loop(self, local_conn, session_id):
        """从本地服务读取数据，发回隧道"""
        try:
            while self.running and self.server_conn:
                try:
                    data = local_conn.recv(BUFFER_SIZE)
                    if not data:
                        break
                    
                    header = struct.pack('>III', 0, session_id, len(data))
                    if self.server_conn:
                        self.server_conn.sendall(header + data)
                except:
                    break
        except:
            pass
        finally:
            self._close_session(session_id)
    
    def _close_session(self, session_id):
        """关闭会话"""
        with self.session_lock:
            if session_id in self.sessions:
                try:
                    self.sessions[session_id].close()
                except:
                    pass
                del self.sessions[session_id]
    
    def _cleanup_sessions(self):
        """清理所有会话"""
        with self.session_lock:
            for sid, sock in list(self.sessions.items()):
                try:
                    sock.close()
                except:
                    pass
            self.sessions.clear()
