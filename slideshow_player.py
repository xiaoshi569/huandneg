#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
图片幻灯片播放器
支持循环播放、自定义切换时间、暂停/继续、手动控制等功能
"""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from PIL import Image, ImageTk
import os
import threading
import time
import json

class PopupPlayer:
    """纯净的弹窗播放器，只显示图片内容"""
    
    def __init__(self, parent, image_files, current_index, display_mode):
        self.parent = parent
        self.image_files = image_files
        self.current_index = current_index
        self.display_mode = display_mode
        
        # 创建弹窗窗口
        self.window = tk.Toplevel(parent.root)
        self.window.title("图片播放")
        self.window.geometry("800x600")
        self.window.configure(bg='black')
        
        # 允许窗口大小调整
        self.window.resizable(True, True)
        
        # 设置窗口属性，确保可被其他程序捕获
        self.window.wm_attributes('-topmost', False)
        self.window.wm_attributes('-toolwindow', False)
        
        # 强制设置窗口为普通窗口
        try:
            self.window.wm_attributes('-alpha', 1.0)  # 完全不透明
            self.window.wm_attributes('-disabled', False)
        except:
            pass
        
        # 无边框模式控制变量（由主程序控制）
        self.borderless_mode = False
        # 保存原始窗口样式，用于恢复
        self.original_style = None
        self.original_ex_style = None
        
        # 创建图片显示区域（纯净显示，无控制元素）
        self.image_label = tk.Label(self.window, bg='black', bd=0, highlightthickness=0)
        self.image_label.pack(fill=tk.BOTH, expand=True, padx=0, pady=0)
        
        # 绑定键盘事件（仅保留基础功能）
        self.window.bind('<Left>', lambda e: self.prev_image())
        self.window.bind('<Right>', lambda e: self.next_image())
        self.window.bind('<space>', lambda e: self.toggle_play())
        self.window.bind('<Escape>', lambda e: self.close())
        self.window.bind('<Return>', lambda e: self.toggle_fullscreen())
        self.window.bind('<t>', lambda e: self.toggle_topmost())  # T键切换置顶
        self.window.focus_set()
        
        # 为无边框模式添加拖动功能
        self.drag_data = {"x": 0, "y": 0, "dragging": False, "last_move_time": 0}
        self.image_label.bind("<Button-1>", self.start_drag)
        self.image_label.bind("<B1-Motion>", self.do_drag)
        self.image_label.bind("<ButtonRelease-1>", self.end_drag)
        
        # 创建简化的右键菜单
        self.context_menu = tk.Menu(self.window, tearoff=0)
        self.topmost_var = tk.BooleanVar()
        self.context_menu.add_checkbutton(label="置顶模式", variable=self.topmost_var, command=self.toggle_topmost)
        self.context_menu.add_command(label="切换全屏", command=self.toggle_fullscreen)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="关闭弹窗", command=self.close)
        
        # 绑定右键菜单
        self.window.bind("<Button-3>", self.show_context_menu)
        self.image_label.bind("<Button-3>", self.show_context_menu)
        
        # 播放控制变量
        self.is_playing = False
        self.timer_thread = None
        self.stop_timer = False
        self.auto_resize = True  # 默认启用自适应大小
        
        # 防止重复切换的锁机制
        self.switching_lock = False
        
        # 窗口关闭事件
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        
        # 显示当前图片
        self.show_image()
        
        # 设置窗口可见性
        self.setup_window_visibility()
        
        # 初始化时检查并同步主程序的播放状态
        self.window.after(100, self.sync_initial_playback_state)
    
    def setup_window_visibility(self):
        """设置窗口可见性"""
        try:
            self.window.update_idletasks()
            self.window.update()
            self.window.lift()
            self.window.focus_force()
            
            # Windows平台特殊处理
            import platform
            if platform.system() == "Windows":
                try:
                    import ctypes
                    from ctypes import wintypes
                    
                    # 获取窗口句柄
                    hwnd = None
                    try:
                        # 方法1：通过wm_frame获取
                        if self.window.wm_frame():
                            hwnd = int(self.window.wm_frame(), 16)
                    except:
                        pass
                    
                    if not hwnd:
                        try:
                            # 方法2：通过窗口标题查找
                            def enum_windows_proc(hwnd, lParam):
                                length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
                                if length > 0:
                                    buffer = ctypes.create_unicode_buffer(length + 1)
                                    ctypes.windll.user32.GetWindowTextW(hwnd, buffer, length + 1)
                                    if "图片播放" in buffer.value:
                                        lParam.contents = ctypes.c_long(hwnd)
                                        return False
                                return True
                            
                            hwnd_ref = ctypes.c_long(0)
                            ctypes.windll.user32.EnumWindows(
                                ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_long, ctypes.POINTER(ctypes.c_long))(enum_windows_proc),
                                ctypes.byref(hwnd_ref)
                            )
                            if hwnd_ref.value:
                                hwnd = hwnd_ref.value
                        except:
                            pass
                    
                    if hwnd:
                        # 根据是否为无边框模式选择不同的优化策略
                        if self.borderless_mode:
                            self.optimize_borderless_capture(hwnd)
                        else:
                            # 普通模式的捕获优化
                            WS_EX_LAYERED = 0x00080000
                            WS_EX_TRANSPARENT = 0x00000020
                            WS_EX_NOREDIRECTIONBITMAP = 0x00200000
                            
                            # 移除可能阻止捕获的扩展样式
                            ex_style = ctypes.windll.user32.GetWindowLongW(hwnd, -20)  # GWL_EXSTYLE
                            ex_style &= ~WS_EX_LAYERED
                            ex_style &= ~WS_EX_TRANSPARENT  
                            ex_style &= ~WS_EX_NOREDIRECTIONBITMAP
                            ctypes.windll.user32.SetWindowLongW(hwnd, -20, ex_style)
                            
                            # 确保窗口可见
                            ctypes.windll.user32.ShowWindow(hwnd, 1)  # SW_SHOWNORMAL
                            ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0020)  # SWP_NOSIZE | SWP_NOMOVE | SWP_FRAMECHANGED
                            
                            # 强制重绘
                            ctypes.windll.user32.UpdateWindow(hwnd)
                            ctypes.windll.user32.RedrawWindow(hwnd, None, None, 0x0001 | 0x0004 | 0x0100)  # RDW_INVALIDATE | RDW_UPDATENOW | RDW_ALLCHILDREN
                        
                        print(f"弹窗窗口句柄: {hwnd}, 捕获兼容性已优化")
                        
                except Exception as e:
                    print(f"Windows特定设置失败: {e}")
                    
        except Exception as e:
            print(f"窗口可见性设置失败: {e}")
    
    def optimize_borderless_capture(self, hwnd):
        """优化无边框模式的捕获兼容性"""
        try:
            import ctypes
            
            # 获取扩展样式
            GWL_EXSTYLE = -20
            ex_style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            
            # 移除所有可能影响捕获的扩展样式
            WS_EX_LAYERED = 0x00080000
            WS_EX_TRANSPARENT = 0x00000020
            WS_EX_NOREDIRECTIONBITMAP = 0x00200000
            WS_EX_TOOLWINDOW = 0x00000080
            
            # 清除这些样式
            ex_style &= ~WS_EX_LAYERED
            ex_style &= ~WS_EX_TRANSPARENT
            ex_style &= ~WS_EX_NOREDIRECTIONBITMAP
            ex_style &= ~WS_EX_TOOLWINDOW
            
            # 添加有利于捕获的样式
            WS_EX_APPWINDOW = 0x00040000  # 确保在任务栏显示
            ex_style |= WS_EX_APPWINDOW
            
            # 应用新的扩展样式
            ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex_style)
            
            # 强制窗口可见并刷新
            ctypes.windll.user32.ShowWindow(hwnd, 1)  # SW_SHOWNORMAL
            
            # 设置窗口位置，触发重绘
            SWP_FRAMECHANGED = 0x0020
            SWP_NOMOVE = 0x0002
            SWP_NOSIZE = 0x0001
            SWP_NOZORDER = 0x0004
            SWP_SHOWWINDOW = 0x0040
            
            ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 
                                             SWP_FRAMECHANGED | SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)
            
            # 强制更新窗口
            ctypes.windll.user32.UpdateWindow(hwnd)
            ctypes.windll.user32.RedrawWindow(hwnd, None, None, 0x0001 | 0x0004 | 0x0100)
            
            print("🎯 无边框模式捕获兼容性已优化")
            
        except Exception as e:
            print(f"无边框捕获优化失败: {e}")
    
    def sync_initial_playback_state(self):
        """同步初始播放状态"""
        try:
            if self.parent.is_playing and not self.is_playing:
                self.start_slideshow()
            elif not self.parent.is_playing and self.is_playing:
                self.stop_slideshow()
        except Exception as e:
            print(f"同步初始播放状态失败: {e}")
    
    def set_borderless_mode(self, borderless):
        """设置无边框模式（由主程序调用）"""
        self.borderless_mode = borderless
        
        if self.borderless_mode:
            # 使用改进的无边框模式，保持窗口可捕获
            self.apply_borderless_style()
            # 优化无边框模式的显示效果
            self.optimize_borderless_display()
        else:
            # 恢复有边框模式
            self.restore_bordered_style()
            # 恢复普通模式的显示效果
            self.restore_normal_display()
        
        # 强制更新窗口
        self.window.update()
        print(f"弹窗无边框模式: {'开启' if self.borderless_mode else '关闭'}")
        
        # 重新显示当前图片以应用新的显示模式
        if self.image_files:
            self.show_image()
            
        # 无边框模式提示优化建议
        if self.borderless_mode and not self.auto_resize:
            print("💡 提示: 无边框模式下建议启用自适应窗口大小以获得最佳显示效果")
    
    def optimize_borderless_display(self):
        """优化无边框模式的显示效果"""
        try:
            # 在无边框模式下，去除所有可能的边距和边框
            self.image_label.configure(
                bd=0,
                highlightthickness=0,
                padx=0,
                pady=0,
                relief='flat'
            )
            
            # 确保图片标签完全填满窗口
            self.image_label.pack(fill=tk.BOTH, expand=True, padx=0, pady=0)
            
        except Exception as e:
            print(f"优化无边框显示失败: {e}")
    
    def restore_normal_display(self):
        """恢复普通模式的显示效果"""
        try:
            # 恢复正常的标签设置
            self.image_label.configure(
                bd=0,
                highlightthickness=0,
                padx=0,
                pady=0,
                relief='flat'
            )
            
        except Exception as e:
            print(f"恢复普通显示失败: {e}")
    
    def apply_borderless_style(self):
        """应用无边框样式，保持窗口可捕获"""
        try:
            import platform
            if platform.system() == "Windows":
                # Windows下使用API方式移除边框，而不是overrideredirect
                self.apply_windows_borderless()
            else:
                # 其他系统使用传统方式
                self.window.overrideredirect(True)
                self.window.after(100, lambda: self.setup_window_visibility())
        except Exception as e:
            print(f"应用无边框样式失败: {e}")
            # 降级到传统方式
            self.window.overrideredirect(True)
            self.window.after(100, lambda: self.setup_window_visibility())
    
    def apply_windows_borderless(self):
        """Windows下应用无边框样式"""
        try:
            import ctypes
            from ctypes import wintypes
            
            # 等待窗口完全创建
            self.window.update_idletasks()
            
            # 获取窗口句柄
            hwnd = None
            def find_window_callback(hwnd_arg, lParam):
                nonlocal hwnd
                try:
                    if ctypes.windll.user32.IsWindow(hwnd_arg):
                        # 检查窗口标题
                        title_length = ctypes.windll.user32.GetWindowTextLengthW(hwnd_arg)
                        if title_length > 0:
                            title_buffer = ctypes.create_unicode_buffer(title_length + 1)
                            ctypes.windll.user32.GetWindowTextW(hwnd_arg, title_buffer, title_length + 1)
                            if "图片播放" in title_buffer.value:
                                hwnd = hwnd_arg
                                return False  # 停止枚举
                except:
                    pass
                return True  # 继续枚举
            
            # 枚举窗口找到弹窗
            WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
            ctypes.windll.user32.EnumWindows(WNDENUMPROC(find_window_callback), 0)
            
            if hwnd:
                # 获取并保存原始窗口样式
                GWL_STYLE = -16
                GWL_EXSTYLE = -20
                self.original_style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_STYLE)
                self.original_ex_style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                
                print(f"💾 已保存原始样式: style={hex(self.original_style)}, ex_style={hex(self.original_ex_style)}")
                
                # 定义边框相关样式
                WS_CAPTION = 0x00C00000
                WS_THICKFRAME = 0x00040000
                WS_MINIMIZEBOX = 0x00020000
                WS_MAXIMIZEBOX = 0x00010000
                WS_SYSMENU = 0x00080000
                
                # 移除边框相关样式，但保持窗口为正常窗口
                new_style = self.original_style & ~(WS_CAPTION | WS_THICKFRAME | WS_MINIMIZEBOX | WS_MAXIMIZEBOX | WS_SYSMENU)
                
                # 设置新样式
                ctypes.windll.user32.SetWindowLongW(hwnd, GWL_STYLE, new_style)
                
                # 刷新窗口外观
                SWP_FRAMECHANGED = 0x0020
                SWP_NOMOVE = 0x0002
                SWP_NOSIZE = 0x0001
                SWP_NOZORDER = 0x0004
                ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 
                                                 SWP_FRAMECHANGED | SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER)
                
                # 确保窗口可见和可捕获
                self.window.after(200, lambda: self.setup_window_visibility())
                
                print(f"Windows API无边框模式已应用，窗口句柄: {hwnd}")
            else:
                print("未找到弹窗窗口句柄，使用传统无边框模式")
                self.window.overrideredirect(True)
                self.window.after(100, lambda: self.setup_window_visibility())
                
        except Exception as e:
            print(f"Windows API无边框模式失败: {e}")
            # 降级到传统方式
            self.window.overrideredirect(True)
            self.window.after(100, lambda: self.setup_window_visibility())
    
    def restore_bordered_style(self):
        """恢复有边框样式"""
        try:
            import platform
            if platform.system() == "Windows":
                self.restore_windows_bordered()
            else:
                self.simple_restore_border()
        except Exception as e:
            print(f"恢复边框样式失败: {e}")
            # 最终后备方案
            self.simple_restore_border()
    
    def simple_restore_border(self):
        """简单的边框恢复方案（Tkinter方式）"""
        try:
            print("🔄 使用简单方式恢复边框")
            
            # 保存当前状态
            current_geometry = self.window.geometry()
            current_alpha = self.window.wm_attributes('-alpha')
            
            # 重置所有可能影响边框的属性
            self.window.overrideredirect(False)
            self.window.wm_attributes('-topmost', False)
            self.window.wm_attributes('-toolwindow', False)
            self.window.wm_attributes('-disabled', False)
            
            # 强制刷新窗口
            self.window.update_idletasks()
            self.window.update()
            
            # 恢复位置和透明度
            self.window.geometry(current_geometry)
            self.window.wm_attributes('-alpha', current_alpha)
            
            # 确保窗口可见
            self.window.deiconify()
            self.window.lift()
            
            print("✅ 简单方式恢复边框完成")
            
        except Exception as e:
            print(f"❌ 简单恢复边框也失败: {e}")
    
    def restore_windows_bordered(self):
        """Windows下恢复有边框样式"""
        try:
            import ctypes
            from ctypes import wintypes
            
            # 保存当前状态
            current_geometry = self.window.geometry()
            current_alpha = self.window.wm_attributes('-alpha')
            
            # 方法1：尝试通过API恢复窗口样式
            success = self.restore_window_style_api()
            
            if not success:
                # 方法2：重置Tkinter属性
                print("API方式失败，使用Tkinter方式恢复边框")
                self.window.overrideredirect(False)
                self.window.wm_attributes('-topmost', False)
                self.window.wm_attributes('-toolwindow', False)
                
                # 强制刷新窗口
                self.window.update()
                self.window.geometry(current_geometry)
            
            # 恢复透明度
            self.window.wm_attributes('-alpha', current_alpha)
            
            print("✅ 已恢复窗口边框")
            
        except Exception as e:
            print(f"Windows API恢复边框失败: {e}")
            # 最后的降级方式
            self.window.overrideredirect(False)
            self.window.wm_attributes('-topmost', False)
            self.window.wm_attributes('-toolwindow', False)
    
    def restore_window_style_api(self):
        """通过Windows API恢复窗口样式"""
        try:
            import ctypes
            from ctypes import wintypes
            
            # 查找窗口句柄
            hwnd = None
            def find_window_callback(hwnd_arg, lParam):
                nonlocal hwnd
                try:
                    if ctypes.windll.user32.IsWindow(hwnd_arg):
                        title_length = ctypes.windll.user32.GetWindowTextLengthW(hwnd_arg)
                        if title_length > 0:
                            title_buffer = ctypes.create_unicode_buffer(title_length + 1)
                            ctypes.windll.user32.GetWindowTextW(hwnd_arg, title_buffer, title_length + 1)
                            if "图片播放" in title_buffer.value:
                                hwnd = hwnd_arg
                                return False
                except:
                    pass
                return True
            
            # 枚举窗口查找弹窗
            WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
            ctypes.windll.user32.EnumWindows(WNDENUMPROC(find_window_callback), 0)
            
            if hwnd:
                GWL_STYLE = -16
                GWL_EXSTYLE = -20
                
                # 优先使用保存的原始样式
                if self.original_style is not None and self.original_ex_style is not None:
                    print(f"🔄 使用保存的原始样式恢复: style={hex(self.original_style)}, ex_style={hex(self.original_ex_style)}")
                    
                    # 直接恢复原始样式
                    ctypes.windll.user32.SetWindowLongW(hwnd, GWL_STYLE, self.original_style)
                    ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, self.original_ex_style)
                    
                else:
                    # 没有保存的样式，使用默认恢复
                    print("⚠️ 没有保存的原始样式，使用默认边框样式")
                    
                    # 标准窗口样式
                    WS_OVERLAPPED = 0x00000000
                    WS_CAPTION = 0x00C00000
                    WS_SYSMENU = 0x00080000
                    WS_THICKFRAME = 0x00040000
                    WS_MINIMIZEBOX = 0x00020000
                    WS_VISIBLE = 0x10000000
                    
                    new_style = WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_THICKFRAME | WS_MINIMIZEBOX | WS_VISIBLE
                    ctypes.windll.user32.SetWindowLongW(hwnd, GWL_STYLE, new_style)
                    
                    # 标准扩展样式
                    WS_EX_WINDOWEDGE = 0x00000100
                    WS_EX_APPWINDOW = 0x00040000
                    
                    new_ex_style = WS_EX_WINDOWEDGE | WS_EX_APPWINDOW
                    ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, new_ex_style)
                
                # 强制刷新窗口框架
                SWP_FRAMECHANGED = 0x0020
                SWP_NOMOVE = 0x0002
                SWP_NOSIZE = 0x0001
                SWP_NOZORDER = 0x0004
                SWP_SHOWWINDOW = 0x0040
                
                ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 
                                                 SWP_FRAMECHANGED | SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)
                
                # 强制重绘
                ctypes.windll.user32.UpdateWindow(hwnd)
                ctypes.windll.user32.RedrawWindow(hwnd, None, None, 0x0001 | 0x0004)
                
                print(f"✅ 通过API成功恢复边框，窗口句柄: {hwnd}")
                return True
            else:
                print("⚠️ 未找到弹窗窗口句柄")
                return False
                
        except Exception as e:
            print(f"❌ API恢复边框失败: {e}")
            return False
    
    def set_alpha(self, alpha):
        """设置窗口透明度（由主程序调用）"""
        try:
            self.window.wm_attributes('-alpha', alpha)
        except:
            pass
    
    def toggle_topmost(self):
        """切换置顶模式"""
        try:
            # 如果是通过右键菜单调用，则使用菜单的状态
            # 如果是通过快捷键调用，则切换当前状态
            if hasattr(self, 'topmost_var'):
                new_topmost = self.topmost_var.get()
            else:
                current_topmost = self.window.wm_attributes('-topmost')
                new_topmost = not current_topmost
                
            self.window.wm_attributes('-topmost', new_topmost)
            
            # 同步更新变量状态
            if hasattr(self, 'topmost_var'):
                self.topmost_var.set(new_topmost)
                
            print(f"弹窗置顶模式: {'开启' if new_topmost else '关闭'}")
        except Exception as e:
            print(f"切换置顶模式失败: {e}")
            pass
    
    def start_drag(self, event):
        """开始拖动窗口"""
        # 记录初始位置和拖动状态
        self.drag_data["x"] = event.x_root - self.window.winfo_x()
        self.drag_data["y"] = event.y_root - self.window.winfo_y()
        self.drag_data["dragging"] = True
        self.drag_data["last_move_time"] = 0
        
        # 在拖动开始时优化窗口
        self.prepare_for_drag()
    
    def do_drag(self, event):
        """拖动窗口（优化版，减少黑边）"""
        if not self.drag_data.get("dragging", False):
            return
            
        try:
            import time
            current_time = time.time()
            
            # 防抖：限制移动频率，减少重绘
            if current_time - self.drag_data["last_move_time"] < 0.016:  # 约60FPS
                return
            
            self.drag_data["last_move_time"] = current_time
            
            # 计算新位置（使用屏幕坐标）
            new_x = event.x_root - self.drag_data["x"]
            new_y = event.y_root - self.drag_data["y"]
            
            # 使用更高效的移动方法
            if self.borderless_mode:
                self.move_window_optimized(new_x, new_y)
            else:
                self.window.geometry(f"+{new_x}+{new_y}")
                
        except Exception as e:
            print(f"拖动窗口失败: {e}")
    
    def end_drag(self, event):
        """结束拖动"""
        self.drag_data["dragging"] = False
        # 拖动结束后恢复窗口优化
        self.restore_after_drag()
    
    def prepare_for_drag(self):
        """为拖动准备窗口（减少黑边）"""
        try:
            # 在无边框模式下，临时禁用某些可能导致黑边的属性
            if self.borderless_mode:
                # 暂时禁用窗口更新，减少重绘
                self.window.wm_attributes('-alpha', self.window.wm_attributes('-alpha'))
        except:
            pass
    
    def restore_after_drag(self):
        """拖动结束后恢复窗口"""
        try:
            if self.borderless_mode:
                # 强制刷新一次，清除可能的显示问题
                self.window.update_idletasks()
        except:
            pass
    
    def move_window_optimized(self, x, y):
        """优化的窗口移动方法（减少黑边）"""
        try:
            import platform
            
            if platform.system() == "Windows":
                # Windows下使用API直接移动，避免Tkinter的重绘延迟
                self.move_window_with_api(x, y)
            else:
                # 其他系统使用标准方法
                self.window.geometry(f"+{x}+{y}")
                
        except Exception as e:
            # 降级到标准方法
            self.window.geometry(f"+{x}+{y}")
    
    def move_window_with_api(self, x, y):
        """使用Windows API移动窗口（更流畅）"""
        try:
            import ctypes
            from ctypes import wintypes
            
            # 查找窗口句柄
            hwnd = None
            def find_window_callback(hwnd_arg, lParam):
                nonlocal hwnd
                try:
                    if ctypes.windll.user32.IsWindow(hwnd_arg):
                        title_length = ctypes.windll.user32.GetWindowTextLengthW(hwnd_arg)
                        if title_length > 0:
                            title_buffer = ctypes.create_unicode_buffer(title_length + 1)
                            ctypes.windll.user32.GetWindowTextW(hwnd_arg, title_buffer, title_length + 1)
                            if "图片播放" in title_buffer.value:
                                hwnd = hwnd_arg
                                return False
                except:
                    pass
                return True
            
            # 快速查找窗口句柄
            WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
            ctypes.windll.user32.EnumWindows(WNDENUMPROC(find_window_callback), 0)
            
            if hwnd:
                # 使用SetWindowPos移动窗口，比geometry更流畅
                SWP_NOSIZE = 0x0001
                SWP_NOZORDER = 0x0004
                SWP_NOACTIVATE = 0x0010
                SWP_ASYNCWINDOWPOS = 0x4000  # 异步移动，减少阻塞
                
                ctypes.windll.user32.SetWindowPos(
                    hwnd, 0, int(x), int(y), 0, 0,
                    SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_ASYNCWINDOWPOS
                )
            else:
                # 没找到句柄，使用降级方法
                self.window.geometry(f"+{x}+{y}")
                
        except Exception as e:
            # API失败，使用标准方法
            self.window.geometry(f"+{x}+{y}")
    
    def show_context_menu(self, event):
        """显示右键菜单"""
        try:
            # 更新置顶状态显示
            current_topmost = self.window.wm_attributes('-topmost')
            self.topmost_var.set(current_topmost)
            
            self.context_menu.post(event.x_root, event.y_root)
        except Exception as e:
            print(f"显示右键菜单失败: {e}")
            pass
    
    def show_image(self):
        """显示当前图片"""
        if not self.image_files or self.current_index >= len(self.image_files):
            return
            
        try:
            image_path = self.image_files[self.current_index]
            image = Image.open(image_path)
            
            if self.auto_resize:
                # 自适应模式：根据图片尺寸调整窗口
                img_width, img_height = image.size
                
                # 获取屏幕尺寸，确保窗口不会超出屏幕
                screen_width = self.window.winfo_screenwidth()
                screen_height = self.window.winfo_screenheight()
                
                # 计算最大可用尺寸（留出任务栏等空间）
                max_width = screen_width - 100
                max_height = screen_height - 150
                
                # 如果图片太大，按比例缩小
                if img_width > max_width or img_height > max_height:
                    scale_w = max_width / img_width
                    scale_h = max_height / img_height
                    scale = min(scale_w, scale_h)
                    
                    img_width = int(img_width * scale)
                    img_height = int(img_height * scale)
                    image = image.resize((img_width, img_height), Image.Resampling.LANCZOS)
                
                # 无边框模式下的优化处理
                if self.borderless_mode:
                    print(f"自适应模式无边框处理: {img_width}x{img_height}")
                    # 自适应模式下，确保图片尺寸与窗口尺寸完全匹配
                    image = self.optimize_image_for_borderless(image, img_width, img_height)
                
                # 调整窗口大小为图片尺寸
                self.window.geometry(f"{img_width}x{img_height}")
                
                # 让窗口居中显示
                x = (screen_width - img_width) // 2
                y = (screen_height - img_height) // 2
                self.window.geometry(f"{img_width}x{img_height}+{x}+{y}")
            else:
                # 固定窗口模式：使用父窗口的显示模式处理图片
                self.window.update()
                width = self.window.winfo_width()
                height = self.window.winfo_height()
                
                if width > 1 and height > 1:
                    if self.borderless_mode:
                        # 无边框模式：强制填满整个窗口，彻底消除黑边
                        print(f"无边框模式处理图片: 窗口{width}x{height}")
                        image = self.force_fill_window(image, width, height)
                    else:
                        # 有边框模式：使用主程序的显示模式
                        image = self.parent.process_image_by_mode(image, width, height)
            
            # 转换并显示
            photo = ImageTk.PhotoImage(image)
            
            # 直接显示图片
            self.image_label.config(image=photo)
            self.image_label.image = photo
            
            # 强制刷新，确保其他程序能捕获到
            self.window.update_idletasks()
            
            # 更新窗口标题显示当前图片
            filename = os.path.basename(image_path)
            self.window.title(f"图片播放 - {self.current_index + 1}/{len(self.image_files)} - {filename}")
            
        except Exception as e:
            print(f"弹窗播放显示图片错误: {e}")
    
    def optimize_image_for_borderless(self, image, target_width, target_height):
        """为无边框模式优化图片，确保无黑边"""
        try:
            img_width, img_height = image.size
            
            # 如果图片尺寸与目标尺寸不匹配，进行精确调整
            if img_width != target_width or img_height != target_height:
                # 确保图片精确匹配窗口尺寸
                image = image.resize((target_width, target_height), Image.Resampling.LANCZOS)
            
            return image
        except Exception as e:
            print(f"无边框图片优化失败: {e}")
            return image
    
    def force_fill_window(self, image, frame_width, frame_height):
        """强制图片填满整个窗口，彻底消除黑边（无边框模式专用）"""
        try:
            img_width, img_height = image.size
            print(f"原始图片尺寸: {img_width}x{img_height}")
            
            # 在无边框模式下，我们的目标是让图片完全填满窗口
            # 不管原始图片比例如何，都要填满，避免任何黑边
            
            # 方案1: 如果图片比例与窗口比例相近，直接拉伸
            img_ratio = img_width / img_height
            frame_ratio = frame_width / frame_height
            ratio_diff = abs(img_ratio - frame_ratio) / max(img_ratio, frame_ratio)
            
            if ratio_diff <= 0.1:  # 10%以内的差异，直接拉伸
                print(f"比例相近，直接拉伸填充: 比例差异{ratio_diff:.2%}")
                result = image.resize((frame_width, frame_height), Image.Resampling.LANCZOS)
                print(f"拉伸后尺寸: {result.size}")
                return result
            
            # 方案2: 比例差异较大时，缩放+裁剪填充
            print(f"比例差异较大，使用裁剪填充: 比例差异{ratio_diff:.2%}")
            
            # 计算缩放比例（使用max确保能完全覆盖窗口）
            scale_w = frame_width / img_width
            scale_h = frame_height / img_height
            scale = max(scale_w, scale_h)
            print(f"缩放比例: {scale:.3f} (width:{scale_w:.3f}, height:{scale_h:.3f})")
            
            # 缩放图片
            new_width = int(img_width * scale)
            new_height = int(img_height * scale)
            print(f"缩放后尺寸: {new_width}x{new_height}")
            
            scaled_image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
            
            # 如果缩放后大于窗口，进行居中裁剪
            if new_width > frame_width or new_height > frame_height:
                left = max(0, (new_width - frame_width) // 2)
                top = max(0, (new_height - frame_height) // 2)
                right = min(new_width, left + frame_width)
                bottom = min(new_height, top + frame_height)
                
                print(f"裁剪区域: ({left}, {top}, {right}, {bottom})")
                scaled_image = scaled_image.crop((left, top, right, bottom))
                print(f"裁剪后尺寸: {scaled_image.size}")
            
            # 最终确保尺寸精确匹配
            final_width, final_height = scaled_image.size
            if final_width != frame_width or final_height != frame_height:
                print(f"最终调整: {final_width}x{final_height} -> {frame_width}x{frame_height}")
                scaled_image = scaled_image.resize((frame_width, frame_height), Image.Resampling.LANCZOS)
            
            print(f"最终图片尺寸: {scaled_image.size}")
            return scaled_image
            
        except Exception as e:
            print(f"强制填充失败: {e}")
            # 失败时强制拉伸
            return image.resize((frame_width, frame_height), Image.Resampling.LANCZOS)
    
    def process_image_for_borderless(self, image, frame_width, frame_height):
        """为无边框模式处理图片，消除黑边"""
        try:
            img_width, img_height = image.size
            
            # 无边框模式下，强制使用填充策略，确保无黑边
            # 不管主程序使用什么显示模式，弹窗无边框都要填满窗口
            
            # 1. 首先尝试智能填充（类似主程序的smart_fill但更激进）
            img_ratio = img_width / img_height
            frame_ratio = frame_width / frame_height
            
            # 计算比例差异
            ratio_diff = abs(img_ratio - frame_ratio) / max(img_ratio, frame_ratio)
            
            if ratio_diff < 0.15:  # 比例相近（15%以内），直接拉伸填充
                # 轻微拉伸，用户通常不会察觉
                return image.resize((frame_width, frame_height), Image.Resampling.LANCZOS)
            
            # 2. 比例差异较大时，使用裁剪填充确保完全填满
            scale_w = frame_width / img_width
            scale_h = frame_height / img_height
            scale = max(scale_w, scale_h)  # 使用较大的缩放比例，确保填满
            
            # 计算缩放后的尺寸
            new_width = int(img_width * scale)
            new_height = int(img_height * scale)
            
            # 缩放图片
            scaled_image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
            
            # 3. 如果缩放后的图片大于窗口，进行居中裁剪
            if new_width > frame_width or new_height > frame_height:
                # 计算裁剪区域（居中）
                left = max(0, (new_width - frame_width) // 2)
                top = max(0, (new_height - frame_height) // 2)
                right = min(new_width, left + frame_width)
                bottom = min(new_height, top + frame_height)
                
                # 进行裁剪
                scaled_image = scaled_image.crop((left, top, right, bottom))
            
            # 4. 最终安全检查：确保图片尺寸精确匹配窗口
            final_width, final_height = scaled_image.size
            if final_width != frame_width or final_height != frame_height:
                # 如果仍然不匹配，强制调整到精确尺寸
                scaled_image = scaled_image.resize((frame_width, frame_height), Image.Resampling.LANCZOS)
                print(f"无边框模式强制调整尺寸: {final_width}x{final_height} -> {frame_width}x{frame_height}")
            
            return scaled_image
            
        except Exception as e:
            print(f"无边框图片处理失败: {e}")
            # 失败时使用简单拉伸，确保填满窗口
            return image.resize((frame_width, frame_height), Image.Resampling.LANCZOS)
    
    def next_image(self):
        """下一张图片"""
        if not self.image_files or self.switching_lock:
            return
            
        # 设置锁，防止重复切换
        self.switching_lock = True
        
        try:
            self.current_index += 1
            if self.current_index >= len(self.image_files):
                if self.parent.is_loop:
                    self.current_index = 0
                else:
                    self.current_index = len(self.image_files) - 1
                    self.stop_slideshow()
                    return
            
            self.show_image()
            # 同步主窗口（不触发弹窗再次同步）
            self.sync_to_parent()
        finally:
            # 延迟释放锁，防止重复触发
            self.window.after(100, lambda: setattr(self, 'switching_lock', False))
    
    def prev_image(self):
        """上一张图片"""
        if not self.image_files or self.switching_lock:
            return
            
        # 设置锁，防止重复切换
        self.switching_lock = True
        
        try:
            self.current_index -= 1
            if self.current_index < 0:
                if self.parent.is_loop:
                    self.current_index = len(self.image_files) - 1
                else:
                    self.current_index = 0
                    return
            
            self.show_image()
            # 同步主窗口（不触发弹窗再次同步）
            self.sync_to_parent()
        finally:
            # 延迟释放锁，防止重复触发
            self.window.after(100, lambda: setattr(self, 'switching_lock', False))
    
    def toggle_play(self):
        """切换播放状态"""
        if self.is_playing:
            self.stop_slideshow()
        else:
            self.start_slideshow()
        
        # 同步主窗口的播放状态
        self.sync_playback_to_parent()
    
    def start_slideshow(self):
        """开始播放"""
        if not self.image_files:
            return
            
        self.is_playing = True
        self.stop_timer = False
        
        # 弹窗不使用独立定时器，完全依赖主程序同步
        # self.timer_thread = threading.Thread(target=self.slideshow_timer, daemon=True)
        # self.timer_thread.start()
    
    def stop_slideshow(self):
        """停止播放"""
        self.is_playing = False
        self.stop_timer = True
    
    def slideshow_timer(self):
        """播放定时器"""
        while self.is_playing and not self.stop_timer:
            time.sleep(self.parent.interval)
            if self.is_playing and not self.stop_timer:
                self.window.after(0, self.next_image)
    
    def toggle_fullscreen(self):
        """切换全屏模式"""
        try:
            current_state = self.window.wm_attributes('-fullscreen')
            self.window.wm_attributes('-fullscreen', not current_state)
        except:
            pass
    
    def sync_to_parent(self):
        """同步当前状态到主窗口（避免循环同步）"""
        try:
            # 如果主窗口正在切换中，跳过同步
            if hasattr(self.parent, 'switching_lock') and self.parent.switching_lock:
                return
                
            self.parent.current_index = self.current_index
            # 直接调用主窗口的show_image，但临时禁用弹窗同步
            old_popup = self.parent.popup_window
            self.parent.popup_window = None  # 临时断开连接
            self.parent.show_image()
            self.parent.popup_window = old_popup  # 恢复连接
        except Exception as e:
            print(f"同步到主窗口失败: {e}")
    
    def sync_playback_to_parent(self):
        """同步播放状态到主窗口"""
        try:
            if self.is_playing and not self.parent.is_playing:
                # 临时断开弹窗连接，避免循环同步
                old_popup = self.parent.popup_window
                self.parent.popup_window = None
                self.parent.start_slideshow()
                self.parent.popup_window = old_popup
            elif not self.is_playing and self.parent.is_playing:
                # 临时断开弹窗连接，避免循环同步
                old_popup = self.parent.popup_window
                self.parent.popup_window = None
                self.parent.stop_slideshow()
                self.parent.popup_window = old_popup
        except Exception as e:
            print(f"同步播放状态到主窗口失败: {e}")
    
    def close(self):
        """关闭弹窗"""
        self.stop_slideshow()
        if self.window:
            self.window.destroy()
        self.parent.popup_window = None

class SlideshowPlayer:
    def __init__(self, root):
        self.root = root
        self.root.title("图片幻灯片播放器")
        self.root.geometry("1400x850")
        self.root.configure(bg='black')
        
        # 设置DPI感知，改善字体清晰度
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except:
            pass
        
        # 设置窗口图标 - 仅在开发环境中加载外部图标文件
        # 编译后的EXE文件已通过PyInstaller嵌入图标，不需要外部文件
        try:
            # 仅在当前目录存在图标文件且是开发环境时加载
            if os.path.exists("slideshow_player.py") and os.path.exists("slideshow_icon.ico"):
                self.root.iconbitmap("slideshow_icon.ico")
        except:
            pass
        
        # 设置窗口属性，提高与其他程序的兼容性
        self.root.wm_attributes('-topmost', False)  # 确保不是置顶窗口
        try:
            # Windows平台特定设置
            import platform
            if platform.system() == "Windows":
                # 设置窗口为可捕获状态
                self.root.wm_attributes('-disabled', False)
                self.root.wm_attributes('-toolwindow', False)
                # 确保窗口在任务栏中可见
                self.root.wm_state('normal')
        except:
            pass
        
        # 变量初始化
        self.image_files = []
        self.current_index = 0
        self.is_playing = False
        self.is_loop = True
        self.interval = 3.0  # 默认3秒切换
        self.timer_thread = None
        self.stop_timer = False
        self.display_mode = "smart_fill"  # 显示模式
        self.popup_window = None  # 弹窗播放窗口
        
        # 防止重复切换的锁机制
        self.switching_lock = False
        
        # 弹窗无边框模式控制
        self.popup_borderless = False
        self.popup_alpha = 1.0
        
        # 支持的图片格式
        self.supported_formats = ('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp')
        
        # 启动定期同步检查
        self.start_sync_checker()
        
        # 历史记录配置
        self.config_file = "slideshow_config.json"
        self.max_history = 10  # 最多保存10个历史记录
        self.history_folders = []
        
        self.load_config()
        self.setup_ui()
        self.setup_window_visibility()
        
    def setup_ui(self):
        """设置用户界面"""
        # 主框架
        main_frame = tk.Frame(self.root, bg='black')
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 顶部控制面板
        control_frame = tk.Frame(main_frame, bg='#2c2c2c', height=120)
        control_frame.pack(fill=tk.X, side=tk.TOP)
        control_frame.pack_propagate(False)  # 防止frame缩小
        
        # 控制按钮
        btn_frame = tk.Frame(control_frame, bg='#2c2c2c')
        btn_frame.pack(side=tk.LEFT, padx=10, pady=10)
        
        # 选择文件夹按钮
        self.btn_folder = tk.Button(btn_frame, text="选择图片文件夹", 
                                   command=self.select_folder,
                                   bg='#4CAF50', fg='white', font=('Microsoft YaHei', 10))
        self.btn_folder.pack(side=tk.LEFT, padx=5)
        
        # 历史记录下拉菜单（总是显示，但只有在有历史记录时才启用）
        tk.Label(btn_frame, text="历史:", bg='#2c2c2c', fg='white', 
                font=('Microsoft YaHei', 10)).pack(side=tk.LEFT, padx=(10, 2))
        
        self.history_var = tk.StringVar()
        self.history_combo = ttk.Combobox(btn_frame, textvariable=self.history_var,
                                        values=self.get_history_display_names(),
                                        width=20, font=('Microsoft YaHei', 10), state="readonly")
        self.history_combo.pack(side=tk.LEFT, padx=2)
        self.history_combo.bind('<<ComboboxSelected>>', self.load_from_history)
        
        # 根据历史记录状态设置提示文本
        if not self.history_folders:
            self.history_combo.set("(暂无历史记录)")
            self.history_combo.config(state="disabled")
        else:
            self.history_combo.set("选择历史文件夹...")
        
        # 播放/暂停按钮
        self.btn_play = tk.Button(btn_frame, text="播放", 
                                 command=self.toggle_play,
                                 bg='#2196F3', fg='white', font=('Microsoft YaHei', 10))
        self.btn_play.pack(side=tk.LEFT, padx=5)
        
        # 上一张按钮
        self.btn_prev = tk.Button(btn_frame, text="◀ 上一张", 
                                 command=self.prev_image,
                                 bg='#FF9800', fg='white', font=('Microsoft YaHei', 10))
        self.btn_prev.pack(side=tk.LEFT, padx=5)
        
        # 下一张按钮
        self.btn_next = tk.Button(btn_frame, text="下一张 ▶", 
                                 command=self.next_image,
                                 bg='#FF9800', fg='white', font=('Microsoft YaHei', 10))
        self.btn_next.pack(side=tk.LEFT, padx=5)
        
        # 循环播放开关
        self.var_loop = tk.BooleanVar(value=True)
        self.chk_loop = tk.Checkbutton(btn_frame, text="循环播放", 
                                      variable=self.var_loop,
                                      command=self.toggle_loop,
                                      bg='#2c2c2c', fg='white', 
                                      selectcolor='#2c2c2c', font=('Microsoft YaHei', 10))
        self.chk_loop.pack(side=tk.LEFT, padx=10)
        
        # 弹窗播放按钮
        self.btn_popup = tk.Button(btn_frame, text="📺 弹窗播放", 
                                  command=self.open_popup_player,
                                  bg='#9C27B0', fg='white', font=('Microsoft YaHei', 10))
        self.btn_popup.pack(side=tk.LEFT, padx=5)
        
        # 弹窗无边框选项
        self.var_popup_borderless = tk.BooleanVar()
        self.chk_popup_borderless = tk.Checkbutton(btn_frame, text="弹窗无边框", 
                                                  variable=self.var_popup_borderless,
                                                  command=self.toggle_popup_borderless,
                                                  bg='#2c2c2c', fg='white', 
                                                  selectcolor='#2c2c2c', font=('Microsoft YaHei', 10))
        self.chk_popup_borderless.pack(side=tk.LEFT, padx=10)
        
        # 弹窗透明度设置
        popup_alpha_frame = tk.Frame(control_frame, bg='#2c2c2c')
        popup_alpha_frame.pack(side=tk.LEFT, padx=5, pady=10)
        
        tk.Label(popup_alpha_frame, text="弹窗透明度:", 
                bg='#2c2c2c', fg='white', font=('Microsoft YaHei', 10)).pack(side=tk.LEFT)
        
        self.var_popup_alpha = tk.DoubleVar(value=1.0)
        self.popup_alpha_scale = tk.Scale(
            popup_alpha_frame,
            from_=0.3, to=1.0,
            resolution=0.1,
            orient=tk.HORIZONTAL,
            variable=self.var_popup_alpha,
            command=self.update_popup_alpha,
            bg='#2c2c2c',
            fg='white',
            highlightthickness=0,
            length=100
        )
        self.popup_alpha_scale.pack(side=tk.LEFT, padx=5)
        
        # 时间间隔设置
        interval_frame = tk.Frame(control_frame, bg='#2c2c2c')
        interval_frame.pack(side=tk.LEFT, padx=5, pady=10)
        
        tk.Label(interval_frame, text="间隔:", 
                bg='#2c2c2c', fg='white', font=('Microsoft YaHei', 10)).pack(side=tk.LEFT)
        
        self.var_interval = tk.StringVar(value="3.0")
        self.entry_interval = tk.Entry(interval_frame, textvariable=self.var_interval,
                                      width=6, font=('Microsoft YaHei', 10))
        self.entry_interval.pack(side=tk.LEFT, padx=2)
        self.entry_interval.bind('<Return>', self.update_interval)
        
        tk.Label(interval_frame, text="秒", 
                bg='#2c2c2c', fg='white', font=('Microsoft YaHei', 10)).pack(side=tk.LEFT)
        
        # 应用设置按钮
        btn_apply = tk.Button(interval_frame, text="应用", 
                             command=self.update_interval,
                             bg='#4CAF50', fg='white', font=('Microsoft YaHei', 10))
        btn_apply.pack(side=tk.LEFT, padx=5)
        
        # 显示模式设置
        display_frame = tk.Frame(control_frame, bg='#2c2c2c')
        display_frame.pack(side=tk.LEFT, padx=5, pady=10)
        
        tk.Label(display_frame, text="模式:", 
                bg='#2c2c2c', fg='white', font=('Microsoft YaHei', 10)).pack(side=tk.LEFT)
        
        self.var_display_mode = tk.StringVar(value="fit_window")
        display_modes = [
            ("智能填充", "smart_fill"),
            ("适应窗口", "fit_window"),
            ("原始尺寸", "original_size"),
            ("拉伸填充", "stretch_fill"),
            ("裁剪填充", "crop_fill"),
            ("居中显示", "center_display")
        ]
        
        self.display_combo = ttk.Combobox(display_frame, 
                                         values=[mode[0] for mode in display_modes],
                                         width=10, font=('Microsoft YaHei', 10), state="readonly")
        self.display_combo.pack(side=tk.LEFT, padx=2)
        
        # 设置默认显示文本
        self.display_combo.set("智能填充")
        
        self.display_combo.bind('<<ComboboxSelected>>', self.change_display_mode)
        
        
        # 图片显示区域
        self.image_frame = tk.Frame(main_frame, bg='black')
        self.image_frame.pack(fill=tk.BOTH, expand=True)
        
        self.image_label = tk.Label(self.image_frame, bg='black')
        self.image_label.pack(expand=True)
        
        # 底部状态栏
        status_frame = tk.Frame(main_frame, bg='#2c2c2c', height=30)
        status_frame.pack(fill=tk.X, side=tk.BOTTOM)
        status_frame.pack_propagate(False)
        
        self.status_label = tk.Label(status_frame, text="请选择图片文件夹", 
                                    bg='#2c2c2c', fg='white', font=('Microsoft YaHei', 10))
        self.status_label.pack(side=tk.LEFT, padx=10, pady=5)
        
        # 添加菜单栏
        self.create_menu()
        
        # 键盘快捷键
        self.root.bind('<Left>', lambda e: self.prev_image())
        self.root.bind('<Right>', lambda e: self.next_image())
        self.root.bind('<space>', lambda e: self.toggle_play())
        self.root.bind('<Escape>', lambda e: self.root.quit())
        self.root.focus_set()
        
    def select_folder(self):
        """选择图片文件夹"""
        # 设置初始目录为最近使用的文件夹
        initial_dir = self.history_folders[0] if self.history_folders else None
        
        folder_path = filedialog.askdirectory(
            title="选择包含图片的文件夹",
            initialdir=initial_dir
        )
        if folder_path:
            self.load_images(folder_path)
            self.add_to_history(folder_path)
            
    def load_images(self, folder_path):
        """加载文件夹中的图片"""
        self.image_files = []
        
        try:
            for filename in os.listdir(folder_path):
                if filename.lower().endswith(self.supported_formats):
                    self.image_files.append(os.path.join(folder_path, filename))
            
            if self.image_files:
                self.image_files.sort()  # 按文件名排序
                self.current_index = 0
                self.show_image(use_transition=False)  # 加载新文件夹时不使用转场
                # 启用控制按钮
                self.btn_play.config(state=tk.NORMAL)
                self.btn_prev.config(state=tk.NORMAL)
                self.btn_next.config(state=tk.NORMAL)
                
                # 同步弹窗的图片列表
                self.sync_popup_folder()
                
                # 更新状态（包含弹窗同步信息）
                popup_info = " (已同步弹窗)" if self.popup_window else ""
                self.update_status(f"加载了 {len(self.image_files)} 张图片{popup_info}")
            else:
                messagebox.showwarning("警告", "选择的文件夹中没有找到支持的图片文件！")
                self.update_status("没有找到图片文件")
                
        except Exception as e:
            messagebox.showerror("错误", f"加载图片时出错：{str(e)}")
            
    def show_image(self, use_transition=True):
        """显示当前图片"""
        if not self.image_files:
            return
            
        try:
            # 获取当前图片路径
            image_path = self.image_files[self.current_index]
            
            # 打开并调整图片大小
            image = Image.open(image_path)
            
            # 获取显示区域大小
            self.image_frame.update()
            frame_width = self.image_frame.winfo_width()
            frame_height = self.image_frame.winfo_height()
            
            if frame_width > 1 and frame_height > 1:  # 确保窗口已经渲染
                # 根据显示模式处理图片
                image = self.process_image_by_mode(image, frame_width, frame_height)
            
            # 转换为tkinter可用格式
            photo = ImageTk.PhotoImage(image)
            
            # 直接显示图片
            self.image_label.config(image=photo)
            self.image_label.image = photo  # 保持引用
            
            # 强制刷新窗口，确保其他程序能看到更新
            self.root.update_idletasks()
            
            # 更新状态
            filename = os.path.basename(image_path)
            self.update_status(f"{self.current_index + 1}/{len(self.image_files)} - {filename}")
            
        except Exception as e:
            messagebox.showerror("错误", f"显示图片时出错：{str(e)}")
    
            
    def process_image_by_mode(self, image, frame_width, frame_height):
        """根据显示模式处理图片"""
        img_width, img_height = image.size
        
        if self.display_mode == "fit_window":
            # 适应窗口：保持宽高比，缩放适应窗口
            scale_w = frame_width / img_width
            scale_h = frame_height / img_height
            scale = min(scale_w, scale_h, 1.0)  # 不放大，只缩小
            
            new_width = int(img_width * scale)
            new_height = int(img_height * scale)
            
            return image.resize((new_width, new_height), Image.Resampling.LANCZOS)
            
        elif self.display_mode == "smart_fill":
            # 智能填充：保持宽高比，填满窗口，智能选择缩放或裁剪
            img_ratio = img_width / img_height
            frame_ratio = frame_width / frame_height
            
            # 如果比例差异不大(小于20%)，使用拉伸填充
            ratio_diff = abs(img_ratio - frame_ratio) / max(img_ratio, frame_ratio)
            
            if ratio_diff < 0.2:  # 比例相近，轻微拉伸
                return image.resize((frame_width, frame_height), Image.Resampling.LANCZOS)
            else:  # 比例差异大，使用裁剪填充
                scale_w = frame_width / img_width
                scale_h = frame_height / img_height
                scale = max(scale_w, scale_h)  # 使用较大的缩放比例
                
                new_width = int(img_width * scale)
                new_height = int(img_height * scale)
                
                # 先缩放
                resized_image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
                
                # 然后裁剪到窗口大小
                left = (new_width - frame_width) // 2
                top = (new_height - frame_height) // 2
                right = left + frame_width
                bottom = top + frame_height
                
                return resized_image.crop((left, top, right, bottom))
            
        elif self.display_mode == "original_size":
            # 原始尺寸：不缩放
            return image
            
        elif self.display_mode == "stretch_fill":
            # 拉伸填充：拉伸到窗口大小
            return image.resize((frame_width, frame_height), Image.Resampling.LANCZOS)
            
        elif self.display_mode == "crop_fill":
            # 裁剪填充：保持宽高比，裁剪多余部分
            scale_w = frame_width / img_width
            scale_h = frame_height / img_height
            scale = max(scale_w, scale_h)  # 使用较大的缩放比例
            
            new_width = int(img_width * scale)
            new_height = int(img_height * scale)
            
            # 先缩放
            resized_image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
            
            # 然后裁剪到窗口大小
            left = (new_width - frame_width) // 2
            top = (new_height - frame_height) // 2
            right = left + frame_width
            bottom = top + frame_height
            
            return resized_image.crop((left, top, right, bottom))
            
        elif self.display_mode == "center_display":
            # 居中显示：原始尺寸，如果太大则缩小
            if img_width > frame_width or img_height > frame_height:
                # 如果图片太大，缩小到适合窗口
                scale_w = frame_width / img_width
                scale_h = frame_height / img_height
                scale = min(scale_w, scale_h)
                
                new_width = int(img_width * scale)
                new_height = int(img_height * scale)
                
                return image.resize((new_width, new_height), Image.Resampling.LANCZOS)
            else:
                # 如果图片不大，保持原始尺寸
                return image
        
        return image
            
    def next_image(self):
        """下一张图片"""
        if not self.image_files or self.switching_lock:
            return
            
        # 设置锁，防止重复切换
        self.switching_lock = True
        
        try:
            self.current_index += 1
            if self.current_index >= len(self.image_files):
                if self.is_loop:
                    self.current_index = 0
                else:
                    self.current_index = len(self.image_files) - 1
                    self.stop_slideshow()
                    return
                    
            self.show_image()
            # 立即同步弹窗显示
            if self.popup_window is not None:
                try:
                    self.popup_window.current_index = self.current_index
                    self.popup_window.show_image()
                except:
                    self.popup_window = None
        finally:
            # 延迟释放锁，防止重复触发
            self.root.after(100, lambda: setattr(self, 'switching_lock', False))
        
    def prev_image(self):
        """上一张图片"""
        if not self.image_files or self.switching_lock:
            return
            
        # 设置锁，防止重复切换
        self.switching_lock = True
        
        try:
            self.current_index -= 1
            if self.current_index < 0:
                if self.is_loop:
                    self.current_index = len(self.image_files) - 1
                else:
                    self.current_index = 0
                    return
                    
            self.show_image()
            # 立即同步弹窗显示
            if self.popup_window is not None:
                try:
                    self.popup_window.current_index = self.current_index
                    self.popup_window.show_image()
                except:
                    self.popup_window = None
        finally:
            # 延迟释放锁，防止重复触发
            self.root.after(100, lambda: setattr(self, 'switching_lock', False))
        
    def toggle_play(self):
        """切换播放/暂停状态"""
        if self.is_playing:
            self.stop_slideshow()
        else:
            self.start_slideshow()
        
        # 同步弹窗的播放状态
        self.sync_popup_playback()
            
    def start_slideshow(self):
        """开始幻灯片播放"""
        if not self.image_files:
            messagebox.showwarning("警告", "请先选择图片文件夹！")
            return
            
        self.is_playing = True
        self.btn_play.config(text="暂停", bg='#f44336')
        self.stop_timer = False
        
        # 启动定时器线程
        self.timer_thread = threading.Thread(target=self.slideshow_timer, daemon=True)
        self.timer_thread.start()
        
    def stop_slideshow(self):
        """停止幻灯片播放"""
        self.is_playing = False
        self.btn_play.config(text="播放", bg='#2196F3')
        self.stop_timer = True
        
    def slideshow_timer(self):
        """幻灯片定时器"""
        while self.is_playing and not self.stop_timer:
            time.sleep(self.interval)
            if self.is_playing and not self.stop_timer:
                # 使用after方法在主线程中执行UI操作
                self.root.after(0, self.next_image_with_popup_sync)
                
    def next_image_with_popup_sync(self):
        """切换到下一张图片并同步弹窗（确保同时切换）"""
        # 主程序切换
        self.next_image()
        # 立即同步弹窗，确保同时切换
        if self.popup_window is not None:
            try:
                self.popup_window.current_index = self.current_index
                self.popup_window.show_image()
            except:
                self.popup_window = None
    
    def toggle_loop(self):
        """切换循环播放模式"""
        self.is_loop = self.var_loop.get()
    
    def toggle_popup_borderless(self):
        """切换弹窗无边框模式"""
        self.popup_borderless = self.var_popup_borderless.get()
        
        # 如果弹窗已经打开，立即应用设置
        if self.popup_window is not None:
            try:
                self.popup_window.set_borderless_mode(self.popup_borderless)
            except:
                pass
    
    def update_popup_alpha(self, value):
        """更新弹窗透明度"""
        self.popup_alpha = float(value)
        
        # 如果弹窗已经打开，立即应用设置
        if self.popup_window is not None:
            try:
                self.popup_window.set_alpha(self.popup_alpha)
            except:
                pass
        
    def update_interval(self, event=None):
        """更新切换间隔"""
        try:
            new_interval = float(self.var_interval.get())
            if new_interval > 0:
                self.interval = new_interval
                self.update_status(f"切换间隔已设置为 {new_interval} 秒")
            else:
                raise ValueError("间隔必须大于0")
        except ValueError:
            messagebox.showerror("错误", "请输入有效的数字（大于0）")
            self.var_interval.set(str(self.interval))
            
    def change_display_mode(self, event=None):
        """切换显示模式"""
        mode_map = {
            "适应窗口": "fit_window",
            "智能填充": "smart_fill",
            "原始尺寸": "original_size", 
            "拉伸填充": "stretch_fill",
            "裁剪填充": "crop_fill",
            "居中显示": "center_display"
        }
        
        selected_text = self.display_combo.get()
        self.display_mode = mode_map.get(selected_text, "fit_window")
        
        # 重新显示当前图片
        if self.image_files:
            self.show_image()
    
            
    def load_config(self):
        """加载配置文件"""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    self.history_folders = config.get('history_folders', [])
                    # 清理不存在的文件夹
                    self.history_folders = [folder for folder in self.history_folders 
                                          if os.path.exists(folder)]
        except Exception as e:
            print(f"加载配置文件失败: {e}")
            self.history_folders = []
    
    def save_config(self):
        """保存配置文件"""
        try:
            config = {
                'history_folders': self.history_folders
            }
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存配置文件失败: {e}")
    
    def add_to_history(self, folder_path):
        """添加文件夹到历史记录"""
        if folder_path in self.history_folders:
            # 如果已存在，移到最前面
            self.history_folders.remove(folder_path)
        
        self.history_folders.insert(0, folder_path)
        
        # 限制历史记录数量
        if len(self.history_folders) > self.max_history:
            self.history_folders = self.history_folders[:self.max_history]
        
        self.save_config()
        self.update_history_combo()
    
    def get_history_display_names(self):
        """获取历史记录的显示名称"""
        display_names = []
        for folder in self.history_folders:
            folder_name = os.path.basename(folder)
            if len(folder) > 50:
                # 如果路径太长，显示省略版本
                display_name = f"...{folder[-45:]}"
            else:
                display_name = folder
            display_names.append(f"{folder_name} ({display_name})")
        return display_names
    
    def load_from_history(self, event=None):
        """从历史记录加载文件夹"""
        selection = self.history_combo.current()
        if 0 <= selection < len(self.history_folders):
            folder_path = self.history_folders[selection]
            if os.path.exists(folder_path):
                self.load_images(folder_path)
                # 将选择的文件夹移到历史记录最前面
                self.add_to_history(folder_path)
            else:
                messagebox.showerror("错误", f"文件夹不存在：{folder_path}")
                # 从历史记录中移除
                self.history_folders.remove(folder_path)
                self.save_config()
                self.update_history_combo()
    
    def update_history_combo(self):
        """更新历史记录下拉菜单"""
        if hasattr(self, 'history_combo'):
            if self.history_folders:
                self.history_combo['values'] = self.get_history_display_names()
                self.history_combo.config(state="readonly")
                self.history_combo.set("选择历史文件夹...")
            else:
                self.history_combo['values'] = []
                self.history_combo.set("(暂无历史记录)")
                self.history_combo.config(state="disabled")
    
    def create_menu(self):
        """创建菜单栏"""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # 视图菜单
        view_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="视图", menu=view_menu)
        
        view_menu.add_command(label="刷新窗口显示", command=self.refresh_window)
        view_menu.add_separator()
        view_menu.add_command(label="弹窗播放模式", command=self.open_popup_player)
        view_menu.add_separator()
        view_menu.add_command(label="切换置顶模式", command=self.toggle_topmost)
        
        # 帮助菜单
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="帮助", menu=help_menu)
        
        help_menu.add_command(label="使用说明", command=self.show_help)
        help_menu.add_command(label="关于", command=self.show_about)
    
    def refresh_window(self):
        """刷新窗口显示"""
        self.setup_window_visibility()
        self.update_status("已刷新窗口显示设置")
    
    def toggle_topmost(self):
        """切换置顶模式"""
        try:
            current_topmost = self.root.wm_attributes('-topmost')
            new_topmost = not current_topmost
            self.root.wm_attributes('-topmost', new_topmost)
            
            status = "已开启" if new_topmost else "已关闭"
            self.update_status(f"置顶模式{status}")
        except:
            self.update_status("置顶模式切换失败")
    
    def show_help(self):
        """显示帮助信息"""
        help_text = """🎬 图片幻灯片播放器 - 使用帮助

📋 基本操作：
• 选择文件夹或从历史记录中选择
• 设置切换间隔和显示模式
• 使用播放控制按钮或快捷键

📺 弹窗播放模式：
• 点击"📺 弹窗播放"或菜单"视图"→"弹窗播放模式"
• 弹窗只显示纯净的图片内容，无控制界面
• 弹窗完全跟随主程序操作（手动切换和播放控制）
• 支持自适应窗口大小：根据图片尺寸自动调整，无黑边
• 固定窗口模式：保持窗口大小不变，图片适应窗口
• 按回车键可切换全屏模式
• 专为录制和展示设计

⌨️ 快捷键（主窗口和弹窗都支持）：
• 空格键：播放/暂停
• 左/右箭头：切换图片
• ESC：退出程序/关闭弹窗
• 回车键：切换全屏（仅弹窗）

🎛️ 弹窗专用快捷键：
• B键：切换无边框模式
• C键：显示/隐藏控制面板
• T键：切换置顶模式
• 鼠标拖动：移动窗口（无边框模式下）

🔧 弹窗高级功能：
• 无边框模式：完全透明边框，适合屏幕捕获
• 透明度调节：0.3-1.0 可调节窗口透明度
• 拖动支持：无边框模式下点击拖动移动窗口
• 控制面板：可隐藏控制选项，纯净显示

🔧 兼容性问题：
如果其他程序无法捕获窗口内容：
1. 使用弹窗播放模式（推荐）
2. 使用"视图"→"刷新窗口显示"
3. 尝试切换置顶模式

📞 技术支持：
弹窗模式专为录制和捕获优化，推荐使用。"""
        
        messagebox.showinfo("使用帮助", help_text)
    
    def show_about(self):
        """显示关于信息"""
        about_text = """🎬 图片幻灯片播放器 v1.0

✨ 功能特性：
• 支持多种图片格式
• 智能显示模式
• 历史记录功能
• 窗口兼容性优化

🛠️ 技术实现：
• Python + Tkinter GUI
• Pillow 图像处理
• 跨平台兼容

© 2024 个人开发项目"""
        
        messagebox.showinfo("关于", about_text)
    
    def open_popup_player(self):
        """打开弹窗播放模式"""
        if not self.image_files:
            messagebox.showwarning("提示", "请先选择图片文件夹！")
            return
        
        if self.popup_window is not None:
            messagebox.showinfo("提示", "弹窗播放器已经打开！")
            return
        
        try:
            # 询问是否启用自适应窗口大小
            auto_resize = messagebox.askyesno("窗口大小", 
                                            "是否启用自适应窗口大小？\n\n是：窗口会根据图片尺寸自动调整，无黑边\n否：使用固定窗口大小")
            
            self.popup_window = PopupPlayer(
                parent=self,
                image_files=self.image_files,
                current_index=self.current_index,
                display_mode=self.display_mode
            )
            
            # 设置自适应模式
            self.popup_window.auto_resize = auto_resize
            
            # 应用主程序的无边框设置
            self.popup_window.set_borderless_mode(self.popup_borderless)
            self.popup_window.set_alpha(self.var_popup_alpha.get())
            
            # 同步主程序的播放状态到弹窗
            if self.is_playing:
                self.popup_window.start_slideshow()
            
            self.update_status("弹窗播放器已打开 - 在主程序中控制播放")
                
        except Exception as e:
            messagebox.showerror("错误", f"打开弹窗播放器失败：{str(e)}")
    
    
    def sync_popup_image(self):
        """同步弹窗显示的图片（已优化为直接同步）"""
        # 这个方法现在由直接同步替代，保留以防其他地方调用
        if self.popup_window is not None and not self.switching_lock:
            try:
                self.popup_window.current_index = self.current_index
                self.popup_window.show_image()
            except:
                # 如果弹窗已经关闭，清理引用
                self.popup_window = None
    
    def sync_popup_playback(self):
        """同步弹窗的播放状态"""
        if self.popup_window is not None:
            try:
                # 强制同步播放状态
                if self.is_playing != self.popup_window.is_playing:
                    if self.is_playing:
                        self.popup_window.start_slideshow()
                    else:
                        self.popup_window.stop_slideshow()
            except:
                # 如果弹窗已经关闭，清理引用
                self.popup_window = None
    
    def sync_popup_folder(self):
        """同步弹窗的图片文件夹"""
        if self.popup_window is not None:
            try:
                # 更新弹窗的图片列表和索引
                self.popup_window.image_files = self.image_files
                self.popup_window.current_index = self.current_index
                # 显示新的图片
                self.popup_window.show_image()
                print(f"已同步弹窗文件夹，共 {len(self.image_files)} 张图片")
            except:
                # 如果弹窗已经关闭，清理引用
                self.popup_window = None

    def setup_window_visibility(self):
        """设置窗口可见性，确保其他程序可以捕获到窗口内容"""
        try:
            # 刷新窗口，确保完全渲染
            self.root.update_idletasks()
            self.root.update()
            
            # 设置窗口为正常状态
            self.root.lift()  # 提升窗口层级
            self.root.focus_force()  # 强制获得焦点
            
            # Windows平台额外设置
            import platform
            if platform.system() == "Windows":
                try:
                    import ctypes
                    from ctypes import wintypes
                    
                    # 获取窗口句柄
                    hwnd = int(self.root.wm_frame(), 16) if self.root.wm_frame() else None
                    if hwnd:
                        # 设置窗口为可见和可捕获状态
                        # WS_VISIBLE = 0x10000000
                        # WS_EX_NOREDIRECTIONBITMAP = 0x00200000 (移除这个标志)
                        ctypes.windll.user32.ShowWindow(hwnd, 1)  # SW_SHOWNORMAL
                        
                        # 强制重绘窗口
                        ctypes.windll.user32.UpdateWindow(hwnd)
                        ctypes.windll.user32.RedrawWindow(hwnd, None, None, 0x0001 | 0x0004)
                        
                except Exception as e:
                    print(f"Windows特定设置失败: {e}")
                    
        except Exception as e:
            print(f"窗口可见性设置失败: {e}")
    
    def start_sync_checker(self):
        """启动定期同步检查"""
        self.check_popup_sync()
        # 每200毫秒检查一次同步状态，确保及时同步
        self.root.after(200, self.start_sync_checker)
    
    def check_popup_sync(self):
        """检查弹窗同步状态"""
        if self.popup_window is not None:
            try:
                # 检查播放状态是否一致
                if self.is_playing != self.popup_window.is_playing:
                    if self.is_playing:
                        self.popup_window.start_slideshow()
                    else:
                        self.popup_window.stop_slideshow()
                
                # 检查图片索引是否一致
                if self.current_index != self.popup_window.current_index:
                    self.popup_window.current_index = self.current_index
                    self.popup_window.show_image()
                    
            except:
                # 如果弹窗已经关闭，清理引用
                self.popup_window = None

    def update_status(self, message):
        """更新状态栏"""
        self.status_label.config(text=message)

def main():
    """主函数"""
    root = tk.Tk()
    app = SlideshowPlayer(root)
    
    # 窗口关闭事件处理
    def on_closing():
        app.stop_slideshow()
        app.save_config()  # 退出时保存配置
        root.quit()
        
    root.protocol("WM_DELETE_WINDOW", on_closing)
    
    root.mainloop()

if __name__ == "__main__":
    main()
