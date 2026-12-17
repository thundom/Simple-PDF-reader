"""Certificate signatures: choose a certificate, place the signature, and review a file's signatures."""
import datetime
import logging
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from i18n import tr
from signatures import SignatureStore

SIGN_BOX = (210, 64)
STATES = {'valid': '有效：签名后文档未被修改', 'changed': '有效：签名后只添加了签名、表单内容或批注', 'invalid': '无效：文档在签名后被修改，或签名已损坏'}


class CertificateSigning:
    def certificate_signature(self):
        """Ask for the certificate and options, then let the user click the page to place the signature."""
        self.require()
        window = tk.Toplevel(self)
        window.title(tr('数字证书签名'))
        window.transient(self)
        window.resizable(False, False)
        body = ttk.Frame(window, padding=20)
        body.pack(fill='both', expand=True)
        ttk.Label(body, text=tr('用证书签名后，任何人都能验证签名人，以及文档在签名后有没有被改动。'), wraplength=440).pack(anchor='w')
        ttk.Label(body, text=tr('证书文件（.pfx / .p12）'), font=('Segoe UI', 10, 'bold')).pack(anchor='w', pady=(14, 4))
        path = tk.StringVar(value=self.preferences.get('certificate_path', ''))
        row = ttk.Frame(body)
        row.pack(fill='x')
        ttk.Entry(row, textvariable=path, width=44).pack(side='left', fill='x', expand=True)

        def browse():
            chosen = filedialog.askopenfilename(filetypes=[(tr('证书文件'), '*.pfx *.p12')], parent=window)
            if chosen:
                path.set(chosen)
        ttk.Button(row, text=tr('浏览…'), command=browse).pack(side='left', padx=(8, 0))
        ttk.Label(body, text=tr('证书密码')).pack(anchor='w', pady=(10, 2))
        password = tk.StringVar()
        secret = ttk.Entry(body, textvariable=password, show='*')
        secret.pack(fill='x')
        ttk.Button(body, text=tr('没有证书？创建自签名证书…'), command=lambda: self.guard(lambda: self.create_certificate(window, path, password))).pack(anchor='w', pady=(10, 0))
        ttk.Separator(body).pack(fill='x', pady=14)
        ttk.Label(body, text=tr('签名原因（可选）')).pack(anchor='w', pady=(0, 2))
        reason = tk.StringVar()
        ttk.Entry(body, textvariable=reason).pack(fill='x')
        ttk.Label(body, text=tr('签名外观')).pack(anchor='w', pady=(10, 2))
        store = SignatureStore()
        looks = [tr('仅文字')] + [item['name'] for item in store.items]
        look = tk.StringVar(value=looks[0])
        ttk.Combobox(body, textvariable=look, values=looks, state='readonly').pack(fill='x')
        ttk.Label(body, text=tr('可以选择已保存的手写签名，和签名人、日期一起显示。'), foreground=self.palette()['muted'], wraplength=440).pack(anchor='w', pady=(4, 0))

        def proceed():
            if not path.get().strip():
                raise ValueError(tr('请先选择证书文件'))
            import cert_sign
            signer, name = cert_sign.load_identity(path.get().strip(), password.get())
            image = None
            if look.get() in looks[1:]:
                image = store.load(store.items[looks.index(look.get()) - 1]['id'])
            self.preferences['certificate_path'] = path.get().strip()
            self.save_preferences()
            self.hide_toolbar()
            self.certificate_job = {'signer': signer, 'name': name, 'reason': reason.get().strip(), 'image': image}
            self.mode = 'cert_signature'
            self.status.set(tr('点击页面放置数字签名'))
            window.destroy()
        buttons = ttk.Frame(body)
        buttons.pack(fill='x', pady=(18, 0))
        ttk.Button(buttons, text=tr('查看数字签名'), command=lambda: self.guard(lambda: self.digital_signatures(window))).pack(side='left')
        ttk.Button(buttons, text=tr('选择位置并签名'), style='Accent.TButton', command=lambda: self.guard(proceed)).pack(side='right')
        window.bind('<Return>', lambda event: self.guard(proceed))
        if path.get():
            secret.focus_set()
        window.fields = {'path': path, 'password': password, 'reason': reason, 'look': look}
        window.proceed = proceed
        self.theme_dialog(window)
        return window

    def create_certificate(self, parent, path, password):
        window = tk.Toplevel(parent)
        window.title(tr('创建自签名证书'))
        window.transient(parent)
        window.resizable(False, False)
        body = ttk.Frame(window, padding=20)
        body.pack(fill='both', expand=True)
        ttk.Label(body, text=tr('自签名证书能证明文档在签名后没有被改动。其他 PDF 软件会提示签名人身份未经验证；需要验证身份时，请使用证书机构签发的证书。'), wraplength=400).pack(anchor='w')
        values = {}
        for label, key, hidden in [('姓名', 'name', False), ('电子邮件（可选）', 'email', False), ('组织（可选）', 'organization', False), ('证书密码', 'password', True), ('确认证书密码', 'confirm', True)]:
            ttk.Label(body, text=tr(label)).pack(anchor='w', pady=(10, 2))
            values[key] = tk.StringVar()
            ttk.Entry(body, textvariable=values[key], show='*' if hidden else '', width=46).pack(fill='x')

        def create():
            import cert_sign
            if not values['name'].get().strip():
                raise ValueError(tr('请填写姓名'))
            if not values['password'].get():
                raise ValueError(tr('请为证书设置密码'))
            if values['password'].get() != values['confirm'].get():
                raise ValueError(tr('两次密码不一致'))
            target = filedialog.asksaveasfilename(defaultextension='.pfx', initialfile=values['name'].get().strip() + '.pfx', filetypes=[(tr('证书文件'), '*.pfx')], parent=window)
            if not target:
                return
            cert_sign.create_identity(target, values['password'].get(), values['name'].get(), values['email'].get(), values['organization'].get())
            path.set(target)
            password.set(values['password'].get())
            window.destroy()
            messagebox.showinfo(tr('创建自签名证书'), tr('证书已保存。请保管好这个文件和密码：丢失后无法再用同一身份签名。'), parent=parent)
        ttk.Button(body, text=tr('创建并保存证书'), style='Accent.TButton', command=lambda: self.guard(create)).pack(fill='x', pady=(18, 0))
        self.theme_dialog(window)
        return window

    def certificate_lines(self, job, moment):
        lines = [tr('数字签名：{0}').format(job['name']), tr('日期：{0}').format(moment.strftime('%Y-%m-%d %H:%M'))]
        if job['reason']:
            lines.append(tr('原因：{0}').format(job['reason']))
        return lines

    def place_certificate_signature(self, x, y, page):
        """Sign into a new file with the signature's top-left corner at the click, then open it."""
        import cert_sign
        job = self.certificate_job
        width, height = SIGN_BOX
        page_width, page_height = float(page.mediabox.width), float(page.mediabox.height)
        left = max(0, min(x, page_width - width))
        top = max(height, min(y, page_height))
        box = (left, top - height, left + width, top)
        source = self.doc
        if source.dirty and source.digital_signatures and not messagebox.askokcancel(
                tr('数字证书签名'), tr('这个文档已有数字签名，而且有未保存的修改。继续签名会使原有签名失效。'), parent=self):
            return
        target = filedialog.asksaveasfilename(defaultextension='.pdf', initialfile=source.path.stem + '-signed.pdf', filetypes=[('PDF', '*.pdf')], parent=self)
        if not target:
            return
        if Path(target).resolve() == source.path.resolve():
            raise ValueError(tr('请把签名后的文件另存为新文件'))
        self.mode = None
        self.certificate_job = None
        self.status.set(tr('正在签名…'))
        self.update_idletasks()
        logging.getLogger('pyhanko').setLevel(logging.CRITICAL)
        data = source.signing_data()
        cert_sign.sign(data, target, job['signer'], self.page, box, self.certificate_lines(job, datetime.datetime.now()), job['image'],
                       reason=job['reason'], password=source._open_password)
        self.open(target)
        self.status.set(tr('已签名并保存：{0}').format(Path(target).name))

    def digital_signatures(self, parent=None):
        """List the file's certificate signatures with their validity."""
        self.require()
        import cert_sign
        logging.getLogger('pyhanko').setLevel(logging.CRITICAL)
        logging.getLogger('pyhanko_certvalidator').setLevel(logging.CRITICAL)
        items = cert_sign.report(self.doc.path.read_bytes(), self.doc._open_password)
        window = tk.Toplevel(parent or self)
        window.title(tr('数字签名'))
        window.transient(parent or self)
        body = ttk.Frame(window, padding=20)
        body.pack(fill='both', expand=True)
        if not items:
            ttk.Label(body, text=tr('这个文档没有数字签名。')).pack(anchor='w')
        if items and self.doc.dirty:
            ttk.Label(body, text=tr('下面是已保存文件的签名状态；当前有未保存的修改。'), foreground=self.palette()['muted']).pack(anchor='w', pady=(0, 8))
        for number, item in enumerate(items, 1):
            if number > 1:
                ttk.Separator(body).pack(fill='x', pady=12)
            ttk.Label(body, text=tr('签名 {0}').format(number) + '    ' + (item['signer'] or tr('未知签名人')), font=('Segoe UI', 10, 'bold')).pack(anchor='w')
            ttk.Label(body, text=tr(STATES[item['state']]), wraplength=460).pack(anchor='w', pady=(4, 0))
            ttk.Label(body, text=tr('身份：证书受 Windows 信任') if item['trusted'] else tr('身份：未经验证（自签名证书或未知颁发者）'), wraplength=460).pack(anchor='w')
            if item['time']:
                ttk.Label(body, text=tr('签名时间：{0}（来自签名人电脑的时钟）').format(item['time'].astimezone().strftime('%Y-%m-%d %H:%M'))).pack(anchor='w')
            if item['reason']:
                ttk.Label(body, text=tr('原因：{0}').format(item['reason']), wraplength=460).pack(anchor='w')
        ttk.Button(body, text=tr('关闭'), command=window.destroy).pack(anchor='e', pady=(16, 0))
        self.theme_dialog(window)
        window.signature_report = items
        return window

    def confirm_signed_save(self):
        """Saving rewrites the file, which breaks certificate signatures; ask first."""
        if not self.doc or not getattr(self.doc, 'digital_signatures', 0):
            return True
        return messagebox.askokcancel(tr('数字签名'), tr('这个文档带有数字签名。保存修改会使签名失效。要继续保存吗？'), parent=self)

    def announce_signatures(self):
        if self.doc and getattr(self.doc, 'digital_signatures', 0):
            self.status.set(tr('此文档带有数字签名。可在“签名”菜单中查看。'))
