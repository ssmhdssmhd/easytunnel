#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EasyTunnel 打包脚本（Linux/Mac）
将Python运行环境完全内置，用户无需安装Python
"""

import subprocess
import sys
import os
import shutil


def check_python():
    try:
        result = subprocess.run([sys.executable, '--version'], capture_output=True, text=True)
        print(f"  Python 版本: {result.stdout.strip()}")
        return True
    except:
        return False


def install_pyinstaller():
    print("[2/5] 检查/安装 PyInstaller...")
    try:
        result = subprocess.run(
            [sys.executable, '-m', 'PyInstaller', '--version'],
            capture_output=True, text=True
        )
        print(f"  PyInstaller 版本: {result.stdout.strip()}")
    except:
        print("  未安装，正在安装...")
        subprocess.run([sys.executable, '-m', 'pip', 'install', 'pyinstaller'], check=True)
        print("  安装成功")


def clean_build():
    print("[3/5] 清理旧的构建文件...")
    for d in ['build', 'dist']:
        if os.path.exists(d):
            shutil.rmtree(d)
    print("  清理完成")


def build_app(mode='single'):
    """mode: single(单文件) or dir(单目录)"""
    print(f"[4/5] 开始打包 ({'单文件模式' if mode == 'single' else '单目录模式'})...")
    
    spec_file = 'EasyTunnel.spec' if mode == 'single' else 'EasyTunnel_dir.spec'
    
    cmd = [
        sys.executable, '-m', 'PyInstaller',
        '--noconfirm', '--clean',
        spec_file
    ]
    
    subprocess.run(cmd, check=True)
    print("  打包成功")


def main():
    print("=" * 50)
    print(" EasyTunnel - 打包工具 (Linux/Mac)")
    print(" 内置Python运行环境，无需安装Python即可运行")
    print("=" * 50)
    print()
    
    print("[1/5] 检查 Python 环境...")
    if not check_python():
        print("错误: 未找到 Python，请先安装 Python 3.8+")
        sys.exit(1)
    print()
    
    install_pyinstaller()
    print()
    
    clean_build()
    print()
    
    print("请选择打包模式:")
    print("  1. 单文件模式 (单个可执行文件) - 推荐")
    print("  2. 单目录模式 (文件夹形式)")
    print()
    
    try:
        choice = input("请输入选择 [1 或 2] (默认1): ").strip()
    except:
        choice = '1'
    
    if not choice:
        choice = '1'
    
    mode = 'single' if choice == '1' else 'dir'
    print()
    
    build_app(mode)
    print()
    
    print("[5/5] 打包完成！")
    print()
    print("=" * 50)
    
    if mode == 'single':
        exe_path = os.path.join(os.getcwd(), 'dist', 'EasyTunnel')
        print(f"  输出文件: {exe_path}")
        if os.path.exists(exe_path):
            size = os.path.getsize(exe_path)
            print(f"  文件大小: {size / 1024 / 1024:.1f} MB")
    else:
        dir_path = os.path.join(os.getcwd(), 'dist', 'EasyTunnel')
        print(f"  输出目录: {dir_path}")
        print(f"  主程序: {os.path.join(dir_path, 'EasyTunnel')}")
    
    print("=" * 50)
    print()
    print("特点:")
    print("  - Python运行环境完全内置")
    print("  - 用户电脑无需安装Python")
    print("  - 绿色免安装，直接运行")
    print()


if __name__ == '__main__':
    main()
