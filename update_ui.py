"""Check GitHub for a new version and upgrade in place with one click."""
import queue
import threading
import tkinter as tk
import webbrowser
from tkinter import ttk, messagebox

import updater
from i18n import tr
from version import VERSION

CHECK_DELAY = 8000
CHECK_EVERY = 6 * 3600 * 1000
KIND_HINTS = {'portable': '便携版不能自动升级，请从发布页下载新的便携版。',
              'msi': 'MSI 安装版不能自动升级。请在 Windows 设置中卸载 MSI 版，再从发布页下载 EXE 安装程序。',
              'source': '当前从源码运行，请用 git pull 更新。',
              'private': '个人版不从 GitHub 自动升级（公开版不含个人功能）；新版本由本地安装包提供。'}


class Updates:
    new_release = None
    update_checking = False
    update_window = None

    def start_update_checks(self):
        # A little after start, so opening a file comes first, then every 6 hours.
        # The personal edition is delivered locally and never offered a public release.
        if updater.install_kind() != 'private':
            self.after(CHECK_DELAY, self.scheduled_update_check)

    def scheduled_update_check(self):
        self.after(CHECK_EVERY, self.scheduled_update_check)
        if self.preferences.get('check_updates', True):
            self.check_updates(manual=False)

    def in_background(self, work, done, tick=None):
        """Run work() on a thread; done(value, error) and tick() run on the Tk thread."""
        results = queue.Queue()

        def target():
            try:
                results.put((work(), None))
            except BaseException as error:
                results.put((None, error))
        threading.Thread(target=target, daemon=True).start()

        def poll():
            if not self.winfo_exists():
                return
            try:
                value, error = results.get_nowait()
            except queue.Empty:
                if tick:
                    tick()
                self.after(150, poll)
                return
            self.guard(lambda: done(value, error))
        self.after(150, poll)

    def check_updates(self, manual=True):
        if self.update_checking:
            return
        self.update_checking = True

        def done(release, error):
            self.update_checking = False
            if error:
                # Offline or GitHub unreachable: only a manual check says so; the next check tries again.
                if manual:
                    messagebox.showerror(tr('检查更新'), tr('无法连接 GitHub，请检查网络后重试。'), parent=self)
                return
            if updater.is_newer(release):
                self.new_release = release
            if manual:
                self.show_update(release)
            elif self.new_release and self.preferences.get('skip_update') != updater.display(self.new_release.version):
                self.prompt_update()
        self.in_background(updater.latest, done)

    def prompt_update(self):
        # Never interrupt typing, another dialog or a minimized window: ask again in a minute.
        busy = self.text_editor or self.state() == 'iconic' or any(isinstance(w, tk.Toplevel) and w.winfo_viewable() for w in self.winfo_children())
        if busy:
            self.after(60000, self.prompt_update)
        elif self.new_release and not (self.update_window and self.update_window.winfo_exists()):
            self.show_update(self.new_release, prompted=True)

    def show_update(self, release, prompted=False):
        if self.update_window and self.update_window.winfo_exists():
            self.update_window.destroy()
        window = tk.Toplevel(self)
        self.update_window = window
        window.title(tr('检查更新'))
        window.transient(self)
        window.resizable(False, False)
        background = ttk.Style(self).lookup('TFrame', 'background') or '#f6f7f9'
        body = ttk.Frame(window, padding=20)
        body.pack(fill='both', expand=True)
        ttk.Label(body, text=tr('当前版本 {0}').format(VERSION), background=background).pack(anchor='w')
        newer = updater.is_newer(release)
        if release is None:
            status = tr('GitHub 上还没有发布的版本。')
        elif newer:
            status = tr('发现新版本 {0}').format(updater.display(release.version))
        else:
            status = tr('已是最新版本（{0}）').format(VERSION)
        status_var = tk.StringVar(value=status)
        ttk.Label(body, textvariable=status_var, font=('Segoe UI', 12, 'bold'), background=background).pack(anchor='w', pady=(6, 10))
        if newer and release.notes.strip():
            notes = tk.Text(body, width=70, height=12, wrap='word', font=('Segoe UI', 10), relief='solid', bd=1)
            notes.insert('1.0', release.notes.strip())
            notes.configure(state='disabled')
            notes.pack(fill='both', expand=True)
        kind = updater.install_kind()
        can_install = newer and release.asset_url and kind == 'installer'
        if newer and not can_install:
            hint = KIND_HINTS.get(kind, '这个版本没有安装程序，请打开发布页查看。')
            ttk.Label(body, text=tr(hint), wraplength=480, foreground='#677589', background=background).pack(anchor='w', pady=(10, 0))
        bar = ttk.Progressbar(body, length=480, mode='determinate')
        buttons = ttk.Frame(body)
        buttons.pack(fill='x', pady=(16, 0))
        cancel = [False]
        window.protocol('WM_DELETE_WINDOW', lambda: (cancel.__setitem__(0, True), window.destroy()))

        def upgrade():
            for child in buttons.winfo_children():
                child.configure(state='disabled')
            bar.pack(before=buttons, fill='x', pady=(12, 0))
            progress = [0, release.size]

            def tick():
                if window.winfo_exists() and progress[1]:
                    bar['value'] = 100 * progress[0] / progress[1]
                    status_var.set(tr('正在下载 {0:.1f} / {1:.1f} MB').format(progress[0] / 1e6, progress[1] / 1e6))

            def downloaded(path, error):
                if cancel[0]:
                    return
                if error:
                    for child in buttons.winfo_children():
                        child.configure(state='normal')
                    bar.pack_forget()
                    status_var.set(status)
                    raise error
                self.install_update(path)
            self.in_background(lambda: updater.download(release, lambda d, t: progress.__setitem__(slice(None), [d, t]), lambda: cancel[0]),
                               downloaded, tick)

        def skip():
            self.preferences['skip_update'] = updater.display(release.version)
            self.save_preferences()
            window.destroy()
        if can_install:
            ttk.Button(buttons, text=tr('立即升级'), style='Accent.TButton', command=lambda: self.guard(upgrade)).pack(side='left')
            ttk.Button(buttons, text=tr('以后再说'), command=window.destroy).pack(side='left', padx=8)
            if prompted:
                ttk.Button(buttons, text=tr('跳过此版本'), command=lambda: self.guard(skip)).pack(side='left')
        else:
            ttk.Button(buttons, text=tr('关闭'), command=window.destroy).pack(side='left')
        ttk.Button(buttons, text=tr('GitHub 发布页'), command=lambda: webbrowser.open(release.page if release else updater.RELEASES_PAGE)).pack(side='right')

    def install_update(self, path):
        if not self.discard():
            if self.update_window and self.update_window.winfo_exists():
                self.update_window.destroy()
            messagebox.showinfo(tr('检查更新'), tr('安装包已下载。保存修改后再次点击“立即升级”即可安装。'), parent=self)
            return
        updater.launch_installer(path)
        self.guard(self.remember)
        self.destroy()
