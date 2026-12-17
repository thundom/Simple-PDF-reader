"""Chinese source strings, English and Japanese desktop translations."""
import json
from library import DATA_DIR
LANGUAGES={'English':'en','简体中文':'zh','日本語':'ja'}
language='en'
try: language=json.loads((DATA_DIR/'preferences.json').read_text('utf-8')).get('language','en')
except (OSError,ValueError): pass
if language not in LANGUAGES.values(): language='en'
CATALOG={}
def rows(value):
    for row in value.strip().splitlines():
        zh,en,ja=(v.replace('\\n','\n') for v in row.split('|')); CATALOG[zh]=(en,ja)
rows(r'''
打开 PDF|Open PDF|PDF を開く
最近阅读|Recent files|最近のファイル
保存副本|Save a copy|コピーを保存
编辑工具|Edit PDF|PDF を編集
创建 PDF|Create PDF|PDF を作成
云端书库|Cloud library|クラウドライブラリ
关联 PDF|Associate PDF|PDF の関連付け
打印|Print|印刷
适应宽度|Fit width|幅に合わせる
未打开文件|No document open|ファイルが開かれていません
页面导航|Pages|ページ
你的私人 PDF 书库  ·  免费 / MIT|Your private PDF library · Free / MIT|プライベート PDF ライブラリ · 無料 / MIT
打开 PDF 开始阅读\n\n支持密码文件、页面编辑与本地转换|Open a PDF to start reading\n\nPassword PDFs, page tools and local conversion|PDF を開いて読書を開始\n\nパスワード PDF・ページ編集・ローカル変換
就绪 · 文件不会上传到服务器|Ready · Files stay local unless you upload to Drive|準備完了 · Drive にアップロードするまでローカルで処理
操作未完成|Operation failed|操作に失敗しました
请先打开 PDF|Open a PDF first|先に PDF を開いてください
单页|Single page|単一ページ
双页|Two pages|見開きページ
连续滚动|Continuous scrolling|連続スクロール
双页连续|Two-page scrolling|見開き連続スクロール
添加文字|Add text|テキストを追加
区域高亮|Highlight|ハイライト
旋转页面|Rotate page|ページを回転
删除页面|Delete page|ページを削除
撤销|Undo|元に戻す
合并文件|Merge PDFs…|PDF を結合…
提取页面|Extract pages|ページを抽出
分割 PDF|Split PDF|PDF を分割
加密 PDF|Protect PDF|PDF を保護
解密另存|Save decrypted copy|復号して保存
导出 PNG|Export PNG|PNG に書き出し
查找文字|Find text|テキストを検索
每页一个文件|One file per page|1 ページごとに分割
每 N 页一个文件|Every N pages|N ページごとに分割
自定义分段|Custom groups|カスタム範囲
选择目录并分割|Choose folder and split|フォルダーを選択して分割
选择分割文件保存目录|Select output folder|保存先フォルダーを選択
分割输出为未加密 PDF；原文件保留。|Split files are unencrypted; the source is preserved.|分割ファイルは暗号化されません。元のファイルは保持されます。
范围起始页不能大于结束页|Range start must not exceed its end|開始ページは終了ページ以下にしてください
页码超出范围|Page number out of range|ページ番号が範囲外です
N 至少为 1|N must be at least 1|N は 1 以上にしてください
打印 PDF|Print PDF|PDF を印刷
打印机|Printer|プリンター
份数|Copies|部数
未找到打印机，请先安装打印机驱动|No printers found. Install a printer driver first.|プリンターが見つかりません。ドライバーをインストールしてください。
份数必须在 1 到 99 之间|Copies must be between 1 and 99|部数は 1〜99 にしてください
打印任务已提交到打印机|Print job submitted|印刷ジョブを送信しました
未保存的修改|Unsaved changes|未保存の変更
放弃未保存的修改？|Discard unsaved changes?|未保存の変更を破棄しますか？
密码文件|Password-protected file|パスワード付きファイル
输入 PDF 密码：|PDF password:|PDF パスワード：
继续阅读|Continue reading|読書を続ける
云盘操作失败|Cloud operation failed|クラウド操作に失敗しました
云盘操作正在进行，请稍候|Cloud operation in progress. Please wait.|クラウド操作中です。お待ちください。
云盘操作进行中…|Working with Google Drive…|Google Drive 処理中…
私人云端书库|Private cloud library|プライベートクラウドライブラリ
在官方网页安全登录，将 PDF 与阅读位置备份到自己的云盘。|Sign in on Google's website to back up PDFs and reading progress.|Google の公式ページでログインし、PDF と読書位置をバックアップします。
云盘操作完成|Cloud operation complete|クラウド操作が完了しました
请先另存当前编辑版本，再同步；云端上传的是磁盘上已保存的 PDF|Save your edits before syncing. Drive receives the saved PDF.|同期する前に編集を保存してください。保存済み PDF がアップロードされます。
请先选择云端书籍|Select a cloud book first|クラウドの本を選択してください
网页登录|Sign in with browser|ブラウザーでログイン
刷新书库|Refresh library|ライブラリを更新
上传当前书籍与进度|Upload PDF and progress|PDF と読書位置をアップロード
退出登录|Sign out|ログアウト
已清除本机云盘令牌；撤销授权可到云盘账户设置完成|Local token removed. Revoke access in your Google account settings.|ローカルトークンを削除しました。アクセス権の取消は Google アカウント設定で行えます。
同步为手动一键上传；多设备以最后一次上传的进度为准。加密 PDF 保持原文件加密。|Sync manually with one click. Latest upload wins. Encrypted PDFs remain encrypted.|ワンクリックで手動同期。最新アップロードの読書位置が優先され、暗号化 PDF は暗号化のままです。
有未保存修改|Unsaved changes|未保存の変更あり
阅读进度自动保存|Reading progress saved automatically|読書位置を自動保存
已保存（未加密）；需要密码保护请使用“加密 PDF”|Saved unencrypted. Use Protect PDF for password protection.|暗号化せず保存しました。パスワード保護には「PDF を保護」を使用してください。
输入待合并 PDF 的密码：|Password for the PDF to combine:|結合する PDF のパスワード：
页码（例如 1,3,5），按输入顺序导出：|Pages (e.g. 1,3,5), exported in entered order:|ページ番号（例：1,3,5）。入力順に書き出します：
AES-256 加密|AES-256 encryption|AES-256 暗号化
新密码：|New password:|新しいパスワード：
确认密码|Confirm password|パスワードを確認
再次输入新密码：|Enter the new password again:|新しいパスワードを再入力：
两次密码不一致|Passwords do not match|パスワードが一致しません
已导出 AES-256 加密 PDF|AES-256 encrypted PDF exported|AES-256 暗号化 PDF を書き出しました
点击页面放置文字|Click the page to place text|ページをクリックしてテキストを配置
依次点击高亮区域的两个角|Click two corners of the highlight area|ハイライト領域の対角を順にクリック
文字（支持中文）：|Text:|テキスト：
再点击另一角完成高亮|Click the opposite corner to finish highlighting|もう一方の角をクリックしてハイライトを完成
高亮的两个角必须在同一页|Both highlight corners must be on the same page|ハイライトの両角は同じページにしてください
查找：|Find:|検索：
查找结果|Search results|検索結果
匹配页：|Matching pages: |一致するページ：
未找到文字；扫描 PDF 需要 OCR，本版本不含 OCR。|No matching text. Use OCR for scanned PDFs.|一致するテキストがありません。スキャン PDF には OCR を使用してください。
选择图片、文本或 Office 文件|Select an image, text or Office file|画像・テキスト・Office ファイルを選択
输出不能覆盖输入文件|Output cannot overwrite the input file|出力先を入力ファイルと同じにできません
正在转换…|Converting…|変換中…
PDF 文件关联|PDF file association|PDF ファイルの関連付け
文件关联|File association|ファイルの関連付け
工具|Tools|ツール
语言|Language|言語
上一页|Previous page|前のページ
下一页|Next page|次のページ
放大|Zoom in|拡大
缩小|Zoom out|縮小
页面显示|Page display|ページ表示
填写和签名|Fill & sign|入力と署名
注释|Comment|注釈
导出 PDF|Export PDF|PDF を書き出し
组织页面|Organize pages|ページを整理
扫描和 OCR|Scan & OCR|スキャンと OCR
保护|Protect|保護
更多工具|More tools|その他のツール
请求电子签名|Request e-signatures|電子署名を依頼
发送以供注释|Send for comments|コメント用に送信
手写签名|Draw signature|署名を描く
图片签名|Image signature|画像の署名
清除|Clear|消去
使用签名|Use signature|署名を使用
点击页面放置签名|Click the page to place your signature|ページをクリックして署名を配置
注释内容：|Comment:|注釈：
点击页面放置注释|Click the page to place a comment|ページをクリックして注釈を配置
高级协作|Online collaboration|オンライン共同作業
本地版不含远程签署、邮件通知或协作服务器。请保存 PDF 后使用自己的邮件或协作服务发送。|This local app has no remote signing, email notifications or collaboration server. Save the PDF and share it using your own email or service.|このローカル版にはリモート署名・メール通知・共同作業サーバーがありません。PDF を保存し、ご自身のメールやサービスで共有してください。
签名是可视图像，不是证书数字签名。|Signature is a visual image, not a certificate-based digital signature.|署名は画像であり、証明書付きデジタル署名ではありません。
纸张|Paper|用紙
方向|Orientation|向き
纵向|Portrait|縦
横向|Landscape|横
缩放|Scaling|倍率
适合|Fit|合わせる
实际大小|Actual size|実際のサイズ
缩小超大页面|Shrink oversized pages|大きいページを縮小
灰度打印|Grayscale|グレースケール
双面|Duplex|両面
单面|One-sided|片面
长边翻转|Long-edge binding|長辺とじ
短边翻转|Short-edge binding|短辺とじ
页码范围|Page range|ページ範囲
逆序|Reverse order|逆順
打印预览|Print preview|印刷プレビュー
当前页|Current page|現在のページ
所有页|All pages|すべてのページ
自定义|Custom|カスタム
驱动属性|Printer properties|プリンターのプロパティ
取消|Cancel|キャンセル
开始打印|Start printing|印刷開始
保存|Save|保存
导出文本|Export text|テキストを書き出し
请选择 PNG 或 UTF-8 文本导出格式。|Choose PNG or UTF-8 text export.|PNG または UTF-8 テキストを選択してください。
未找到 OCR 引擎。请安装免费 Tesseract 及所需语言包后重试。|OCR engine not found. Install free Tesseract and the required language data.|OCR エンジンが見つかりません。無料の Tesseract と必要な言語データをインストールしてください。
OCR 语言（例如 eng、chi_sim、jpn 或 eng+chi_sim）：|OCR languages (e.g. eng, chi_sim, jpn or eng+chi_sim):|OCR 言語（例：eng、chi_sim、jpn、eng+chi_sim）：
OCR 结果|OCR result|OCR 結果
保存文本|Save text|テキストを保存
奇数页|Odd pages|奇数ページ
偶数页|Even pages|偶数ページ
全部|All|すべて
页面筛选|Page filter|ページフィルター
打印期间请勿关闭程序。|Keep the app open while printing.|印刷中はアプリを閉じないでください。
不支持的页面|Unsupported page|未対応のページ
此页有旋转或裁剪偏移，请先另存并规范页面后再添加标记；页面管理仍可使用|This page has rotation or crop offsets. Normalize it before adding marks; page tools remain available.|回転・切り抜きオフセットのあるページです。マーク追加前に正規化してください。ページ管理は利用できます。
已在程序内注册 PDF 文件关联。可以从文件管理器打开 PDF。|PDF association registered. Open PDFs from File Explorer.|PDF の関連付けを登録しました。エクスプローラーから開けます。
已注册 Navo PDF Reader & Editor 为 PDF 打开方式。\nWindows 当前已有默认 PDF 应用，首次切换仍需系统确认：右键 PDF → 打开方式 → 选择其他应用 → 始终使用。|Registered as a PDF handler.\nWindows has an existing default: right-click a PDF → Open with → Choose another app → Always.|PDF の候補アプリとして登録しました。\n既定の変更には Windows の確認が必要です：PDF を右クリック → プログラムから開く → 別のアプリ → 常に使用。
在系统文件管理器中选择 PDF → 打开方式 → Navo PDF Reader & Editor。|Choose PDF → Open with → Navo PDF Reader & Editor in your file manager.|ファイル管理で PDF → プログラムから開く → Navo PDF Reader & Editor を選択してください。
输入 N 或分段页码，例如 1-3;4-6;7,9\n每页一个文件时无需填写。|Enter N or page groups, e.g. 1-3;4-6;7,9\nLeave blank for one file per page.|N または範囲を入力（例：1-3;4-6;7,9）\n1 ページごとの分割では入力不要です。
编辑工具  ·  第 {0} 页|Edit tools · Page {0}|編集ツール · {0} ページ
已保存 {0} 个分割文件|Saved {0} split files|分割ファイルを {0} 個保存しました
删除第 {0} 页？|Delete page {0}?|{0} ページを削除しますか？
  第 {0} 页|  Page {0}|  {0} ページ
第 {0} 页|Page {0}|{0} ページ
{0}  · 第 {1} 页|{0} · Page {1}|{0} · {1} ページ
{0} / {1} 页  ·  {2:.0%}|{0} / {1} · {2:.0%}|{0} / {1} · {2:.0%}
打印：第 {0} 页，副本 {1}/{2}|Printing page {0}, copy {1}/{2}|{0} ページを印刷中、{1}/{2} 部
''')

def tr(text):
    if language=='zh': return text
    pair=CATALOG.get(text)
    return pair[0 if language=='en' else 1] if pair else text

rows(r'''
每张纸页数|Pages per sheet|1 枚あたりのページ数
预览按 5 mm 边距估算；实际以打印机可打印区域为准。|Preview assumes 5 mm margins; printing uses the driver's printable area.|プレビューは余白 5 mm の目安です。実際の印刷はドライバーの印刷可能領域に従います。
LibreOffice 转换失败；检查文件是否损坏或受密码保护|LibreOffice conversion failed; check for corruption or password protection|LibreOffice 変換に失敗しました。破損やパスワード保護を確認してください
转换此文件需要已安装的 Microsoft Office 或 LibreOffice|Converting this file needs Microsoft Office or LibreOffice installed|このファイルの変換には Microsoft Office または LibreOffice が必要です
PDF 没有页面|PDF has no pages|PDF にページがありません
PDF 超过 512 MB 限制|PDF exceeds the 512 MB limit|PDF が 512 MB の上限を超えています
不支持此格式|Unsupported file format|未対応のファイル形式
云盘登录被取消或拒绝|Cloud sign-in was cancelled or denied|クラウドログインが取り消されたか拒否されました
云端文件不是有效的阅读备份|Cloud file is not a valid reading backup|クラウドファイルは有効な読書バックアップではありません
分割页码无效|Invalid split page range|分割ページ範囲が無効です
加密密码不能为空|Encryption password cannot be empty|暗号化パスワードを空にできません
单次同步限制 200 MB，请拆分大文件|Sync is limited to 200 MB per file. Split large PDFs.|同期は 1 ファイル 200 MB までです。大きい PDF は分割してください
备份校验失败|Backup integrity check failed|バックアップの整合性確認に失敗しました
密码错误或需要密码|Incorrect password or password required|パスワードが違うか、必要です
打印任务提交失败|Print job submission failed|印刷ジョブの送信に失敗しました
打印任务未启动或已取消|Print job did not start or was cancelled|印刷ジョブが開始されなかったか取り消されました
打印机无法开始新页|Printer could not start a page|プリンターが新しいページを開始できません
打印目前仅支持 Windows|Printing currently supports Windows only|印刷は現在 Windows のみ対応です
打印页面失败|Page printing failed|ページの印刷に失敗しました
文件关联目前仅支持 Windows|File association currently supports Windows only|ファイル関連付けは現在 Windows のみ対応です
无效的 PDF 文件名|Invalid PDF filename|PDF ファイル名が無効です
无效的登录回调|Invalid sign-in callback|ログインコールバックが無効です
无法连接打印机|Cannot connect to printer|プリンターに接続できません
此版本的开发者尚未完成云盘网页登录注册。完成注册并更新程序后即可点击登录，无需用户输入 ID。|This build has no registered Google OAuth client. Use a configured build; users do not need to enter an ID.|この版には Google OAuth クライアントが登録されていません。設定済み版をご利用ください。利用者の ID 入力は不要です
登录完成，可以关闭此页面。|Sign-in complete. You can close this page.|ログインが完了しました。このページを閉じてください
登录超时，请重试|Sign-in timed out. Try again.|ログインがタイムアウトしました。再試行してください
登录过期，请重新登录|Session expired. Sign in again.|セッションが期限切れです。再度ログインしてください
目标目录已有同名分割文件，请选择另一个目录|Split files already exist. Choose another folder.|同名の分割ファイルがあります。別のフォルダーを選択してください
至少保留一页|At least one page must remain|最低 1 ページは残してください
请先登录云盘|Sign in to Google Drive first|先に Google Drive にログインしてください
进度信息异常|Invalid progress information|読書位置情報が無効です
进度数据无效|Invalid progress data|読書位置データが無効です
阅读布局数据无效|Invalid reading layout data|読書レイアウトデータが無効です
云盘请求失败（HTTP {0}）；检查应用配置、权限和网络|Cloud request failed (HTTP {0}); check app settings, permissions and network|クラウド要求に失敗（HTTP {0}）。アプリ設定・権限・ネットワークを確認してください
填写表单|Fill form|フォームに入力
没有可填写的表单字段。可使用添加文字或签名工具。|No fillable form fields. Use Add text or Fill & sign.|入力可能なフィールドがありません。テキスト追加や署名ツールを使用してください
关于|About|情報
''')

def choose(code):
    global language
    language=code
    DATA_DIR.mkdir(parents=True,exist_ok=True)
    path=DATA_DIR/'preferences.json'
    try: settings=json.loads(path.read_text('utf-8'))
    except (OSError,ValueError): settings={}
    settings['language']=code
    path.write_text(json.dumps(settings),encoding='utf-8')

rows(r"""
文件|File|ファイル
编辑|Edit|編集
视图|View|表示
签名|Sign|署名
窗口|Window|ウィンドウ
帮助|Help|ヘルプ
主页|Home|ホーム
跳转页面|Go to page|ページへ移動
输入页码后按 Enter|Enter a page number, then press Enter|ページ番号を入力し Enter を押してください
重新打开上次文件|Reopen last file|最後のファイルを再度開く
关闭文件|Close document|文書を閉じる
文档属性|Document properties|文書のプロパティ
退出|Exit|終了
添加图片|Add image|画像を追加
首选项|Preferences|環境設定
第一页|First page|最初のページ
最后一页|Last page|最後のページ
显示／隐藏页面导航|Show / hide navigation|ナビゲーションを表示／非表示
显示／隐藏工具栏|Show / hide tools|ツールを表示／非表示
自定义快捷工具栏|Customize quick tools|クイックツールをカスタマイズ
全屏|Full screen|全画面表示
最小化|Minimize|最小化
快捷键|Keyboard shortcuts|キーボードショートカット
退出全屏|Exit full screen|全画面表示を終了
返回文档|Return to document|文書に戻る
文件名|Filename|ファイル名
页码|Page number|ページ番号
上次阅读|Last read|最終閲覧
位置|Location|場所
文件已移动或删除，请重新打开。|The file was moved or deleted. Open it again.|ファイルが移動または削除されました。再度開いてください。
移除记录|Remove from recent files|履歴から削除
双击文件继续阅读；文件和进度保存在本机。|Double-click to resume. Files and progress are stored locally.|ダブルクリックで再開します。ファイルと読書位置はローカルに保存されます。
点击页面放置图片|Click a page to place the image|ページをクリックして画像を配置
常规|General|一般
界面语言|Interface language|表示言語
新文件默认页面显示|Default layout for new files|新しいファイルの既定レイアウト
默认收起页面导航|Collapse navigation by default|ナビゲーションを既定で折りたたむ
默认收起工具栏|Collapse tools by default|ツールを既定で折りたたむ
快捷工具栏|Quick tools|クイックツール
选择顶部快捷工具栏显示的功能|Choose actions shown in the top toolbar|上部ツールバーに表示する機能を選択
高级|Advanced|詳細
阅读进度每 5 秒及关闭文档时保存。|Progress is saved every 5 seconds and when closing a document.|読書位置は 5 秒ごとおよび文書を閉じる際に保存されます。
数据目录|Data folder|データフォルダー
本地密码不保存；云盘仅在主动操作时连接。|PDF passwords are not stored. Drive connects only when you request it.|PDF パスワードは保存されません。Drive は操作時のみ接続します。
保存设置|Save preferences|設定を保存
描述|Description|概要
标题|Title|タイトル
作者|Author|作成者
主题|Subject|件名
关键词|Keywords|キーワード
文件大小|File size|ファイルサイズ
页数|Page count|ページ数
页面尺寸|Page size|ページサイズ
源文件未加密|Source file is not encrypted|元ファイルは暗号化されていません
源文件已加密|Source file is encrypted|元ファイルは暗号化されています
安全处理程序|Security handler|セキュリティハンドラー
密钥长度|Key length|キーの長さ
允许打印|Printing allowed|印刷を許可
允许修改|Modification allowed|変更を許可
允许复制|Copying allowed|コピーを許可
允许注释|Annotations allowed|注釈を許可
允许填写表单|Form filling allowed|フォーム入力を許可
辅助功能访问|Accessibility extraction allowed|アクセシビリティ抽出を許可
允许页面组装|Document assembly allowed|文書アセンブリを許可
允许高质量打印|High quality printing allowed|高品質印刷を許可
此处显示源文件声明的权限，不代表程序已强制执行全部权限。|These are permissions declared by the source PDF. The app does not enforce all of them.|元 PDF が宣言する権限です。本アプリはすべての権限を強制するものではありません。
编辑副本保存在内存中；普通另存为输出未加密文件，需用加密功能重新设置密码。|Edits are in memory. Normal Save a copy creates an unencrypted PDF; use Encrypt to protect the output.|編集はメモリ内で行われます。通常のコピー保存は暗号化されません。出力を保護するには暗号化を使用してください。
安全性|Security|セキュリティ
字体|Fonts|フォント
字体名称|Font name|フォント名
类型|Type|種類
编码|Encoding|エンコーディング
嵌入|Embedded|埋め込み
是|Yes|はい
否|No|いいえ
自定义|Custom|カスタム
自定义元数据（JSON 对象，键以 / 开头）|Custom metadata (JSON object, keys start with /)|カスタムメタデータ（JSON オブジェクト、キーは / で始まる）
页面布局|Page layout|ページレイアウト
页面模式|Page mode|ページモード
标签结构|Tagged structure|タグ構造
表单|Forms|フォーム
查看器首选项|Viewer preferences|ビューアー設定
当前页面旋转|Current page rotation|現在のページの回転
修改未保存|Unsaved changes|未保存の変更
元数据必须是键以 / 开头且值为字符串的 JSON 对象。|Metadata must be a JSON object with /-prefixed keys and string values.|メタデータは / で始まるキーと文字列値の JSON オブジェクトである必要があります。
应用元数据修改|Apply metadata changes|メタデータ変更を適用
""")

rows(r"""
顺时针 90°|Clockwise 90°|時計回り 90°
逆时针 90°|Counterclockwise 90°|反時計回り 90°
旋转 180°|Rotate 180°|180° 回転
高亮颜色|Highlight color|ハイライト色
黄色|Yellow|黄
绿色|Green|緑
蓝色|Blue|青
粉色|Pink|ピンク
橙色|Orange|オレンジ
紫色|Purple|紫
选择颜色后，点击区域的两个角|Choose a color, then click two corners of the area|色を選び、範囲の 2 つの角をクリック
已保存的签名|Saved signatures|保存済みの署名
请先绘制签名|Draw a signature first|先に署名を描いてください
保存签名|Save signature|署名を保存
签名名称|Signature name|署名名
请先选择签名|Select a signature first|先に署名を選択してください
使用已保存签名|Use saved signature|保存済みの署名を使用
删除已保存签名|Delete saved signature|保存済みの署名を削除
删除页面签名|Remove page signature|ページの署名を削除
签名保存在本机；页面签名可单独删除。|Signatures are stored locally. Placed signatures can be removed individually.|署名はローカルに保存され、配置した署名は個別に削除できます。
签名 {0}|Signature {0}|署名 {0}
当前页没有可删除的签名；旧版叠加签名需用撤销或原文件恢复。|No removable signatures on this page. Older flattened signatures need Undo or the original PDF.|削除できる署名はありません。旧版の平坦化された署名は、元の PDF または取り消しで復元します。
删除选中签名|Remove selected signature|選択した署名を削除
点击页面签名删除|Click signature to remove|クリックして署名を削除
点击要删除的签名|Click the signature to remove|削除する署名をクリック
PDF 安全设置|PDF security settings|PDF のセキュリティ設定
打开文件需要密码|Require a password to open|文書を開くためのパスワードが必要
打开密码|Open password|文書を開くパスワード
确认打开密码|Confirm open password|文書パスワードを確認
权限密码|Permissions password|権限パスワード
确认权限密码|Confirm permissions password|権限パスワードを確認
打印权限|Printing permission|印刷の権限
禁止打印|Not allowed|印刷不可
低分辨率打印|Low resolution printing|低解像度の印刷
高质量打印|High quality printing|高品質の印刷
打开密码为空或两次不一致|Open password is empty or does not match|文書パスワードが空か一致しません
限制权限时，请设置与打开密码不同的权限密码|Set a distinct permissions password when restricting permissions|権限を制限する場合は文書パスワードと異なる権限パスワードを設定してください
加密另存为|Save encrypted copy|暗号化したコピーを保存
请使用权限密码重新打开文件后修改安全设置或解密另存|Reopen with the permissions password to change security or save a decrypted copy|権限パスワードで開き直してからセキュリティ変更または暗号化解除を行ってください
PDF 安全权限不允许此操作；如有权限，请用权限密码重新打开|PDF permissions do not allow this action. Reopen with the permissions password if authorized.|PDF の権限でこの操作は許可されません。権限がある場合は権限パスワードで開き直してください。
命令|Command|コマンド
界面模板|Interface template|表示テンプレート
橘红|Orange red|オレンジレッド
经典深灰|Classic charcoal|クラシックチャコール
海洋蓝|Ocean Blue|オーシャンブルー
森林绿|Forest green|フォレストグリーン
暖白|Warm cream|ウォームクリーム
启动时打开上次的文件|Reopen the last file on startup|起動時に最後のファイルを開く
恢复上次阅读位置|Restore the last reading position|前回の読書位置を復元
安全选项|Security option|セキュリティ項目
状态|Status|状態
加密方式|Encryption method|暗号化方式
权限密码访问|Opened with permissions password|権限パスワードで開いた
名称|Name|名前
值|Value|値
请输入属性名称|Enter a property name|プロパティ名を入力してください
此属性请在描述页编辑|Edit this property in the Description tab|このプロパティは概要タブで編集してください
添加／更新|Add / update|追加／更新
删除|Delete|削除
Google Drive API 尚未启用。请在 Google Cloud 项目中启用 Drive API，稍后点击刷新。|Google Drive API is disabled. Enable it in the Google Cloud project, then refresh after propagation.|Google Drive API が無効です。Google Cloud プロジェクトで有効にし、反映後に更新してください。
Google 授权范围不足。请退出云盘登录，然后重新网页登录并允许应用专用文件夹访问。|Google authorization is missing the required scope. Sign out and sign in again to grant app-data access.|必要な Google 権限がありません。ログアウトして再度ログインし、アプリデータへのアクセスを許可してください。
Google 桌面应用配置无效，请使用更新后的自用版。|Invalid Google desktop client configuration. Install the latest version.|Google デスクトップクライアントの設定が無効です。更新された個人用ビルドを使用してください。
Google 请求额度受限，请稍后重试。|Google request quota was reached. Try again later.|Google のリクエスト上限に達しました。後で再試行してください。
Google Drive 存储空间不足。|Google Drive storage is full.|Google Drive の容量が不足しています。
""")

rows(r'''
主题|Theme|テーマ
珊瑚晨光|Coral Light|コーラルライト
石墨夜色|Graphite Dark|グラファイトダーク
薄荷花园|Mint Studio|ミントスタジオ
象牙纸张|Ivory Paper|アイボリーペーパー
薰衣草雾|Lavender Mist|ラベンダーミスト
午夜星空|Midnight Blue|ミッドナイトブルー
自定义颜色|Custom colors|カスタムカラー
选择颜色或输入十六进制色值，例如 #F15A24|Choose a color or enter a hex value, such as #F15A24|色を選ぶか #F15A24 のような値を入力してください
强调色|Accent color|アクセントカラー
工具栏与侧栏|Toolbar and sidebars|ツールバーとサイドバー
折叠栏|Collapse rails|折りたたみバー
阅读背景|Reading background|閲覧背景
窗口背景|Window background|ウィンドウ背景
内容与输入区域|Content and inputs|コンテンツと入力欄
选择颜色|Choose color|色を選択
保存并应用颜色|Save and apply colors|保存して色を適用
请输入有效颜色，例如 #F15A24|Enter a valid color, such as #F15A24|#F15A24 のような有効な色を入力してください
已保存 PDF|PDF saved|PDF を保存しました
''')

rows(r'''
切换标签页|Switch tab|タブを切り替え
下一个标签页|Next tab|次のタブ
上一个标签页|Previous tab|前のタブ
拖动以移动工具组|Drag to move this tool group|ドラッグしてツールグループを移動
缩放|Zoom|ズーム
页码|Page number|ページ番号
关闭 {0} 并放弃未保存的修改？|Close {0} and discard unsaved changes?|{0} を閉じ、未保存の変更を破棄しますか？
以下文件有未保存修改，仍然退出？|These files have unsaved changes. Exit anyway?|次のファイルに未保存の変更があります。終了しますか？
同步文件夹名称|Sync folder name|同期フォルダー名
保存文件夹名称|Save folder name|フォルダー名を保存
同步文件夹名称需要 1 到 100 个字符|Sync folder name must contain 1 to 100 characters|同期フォルダー名は 1～100 文字で入力してください
文件夹位于应用专用云盘空间，在 Google Drive 网页中不可见。|The folder is in private app storage and is not visible on the Google Drive website.|フォルダーはアプリ専用領域にあり、Google Drive のウェブ画面には表示されません。
''')

rows(r'''
滚动标签页|Scroll tabs|タブをスクロール
''')

rows(r'''
识别后文字可以选择、复制和高亮。|Recognized text can be selected, copied and highlighted.|認識された文字は選択、コピー、ハイライトできます。
所有页面|All pages|すべてのページ
正在识别页面|Recognizing page|ページを認識中
扫描页面倾斜，请先校正后识别。|The scan is tilted. Straighten it before recognition.|スキャンが傾いています。補正してから認識してください。
已识别文字数量|Recognized word count|認識された単語数
识别完成。拖动选择文字，或选择高亮颜色后拖动。保存 PDF 可保留文字层。|Recognition complete. Drag to select text, or choose a highlight color and drag. Save the PDF to retain its text layer.|認識完了。ドラッグして文字を選択、または色を選んでハイライトできます。文字レイヤーを保持するには PDF を保存してください。
识别文字|Recognize text|文字を認識
拖动选择文字；Ctrl+C 复制|Drag to select text; Ctrl+C to copy|ドラッグで文字を選択、Ctrl+C でコピー
此页为图片，先识别文字吗？|This page is an image. Recognize its text first?|画像のページです。先に文字を認識しますか？
去掉水印|Remove watermark|透かしを削除
删除独立水印对象或与输入完全相同的文字。图片内的水印无法无损删除。|Remove separate watermark objects or exact matching text. Watermarks baked into images cannot be removed losslessly.|独立した透かしや完全一致する文字を削除します。画像に埋め込まれた透かしは無損失では削除できません。
水印文字（可留空）|Watermark text (optional)|透かしの文字（省略可）
删除标记为水印的对象|Remove objects tagged as watermarks|透かしとして指定されたオブジェクトを削除
删除的水印数量|Removed watermark count|削除された透かし数
去掉加密|Remove encryption|暗号化を解除
文件没有加密|The file is not encrypted|このファイルは暗号化されていません
已保存无密码 PDF|Saved a password-free PDF|パスワードなしの PDF を保存しました
选择文字|Select text|文字を選択
拖动选择文字并高亮|Drag to select and highlight text|ドラッグして文字をハイライト
未找到文字；扫描 PDF 请先运行 OCR。|No text found. Run OCR first for scanned PDFs.|文字が見つかりません。スキャン PDF は先に OCR を実行してください。
''')

rows(r'''
更新云端阅读进度|Update cloud reading progress|クラウドの読書位置を更新
关闭前上传最新阅读进度吗？|Upload the latest reading progress before closing?|閉じる前に最新の読書位置をアップロードしますか？
未保存的编辑不会上传；同步的是磁盘上的 PDF 和当前阅读位置。|Unsaved edits are not uploaded. Sync uses the saved PDF and current reading position.|未保存の編集は送信されません。保存済み PDF と現在の読書位置を同期します。
上传并关闭|Upload and close|アップロードして閉じる
不同步，直接关闭|Close without syncing|同期せずに閉じる
取消，保持打开|Cancel, keep open|キャンセルして開いたままにする
云端阅读进度已更新|Cloud reading progress updated|クラウドの読書位置を更新しました
关闭前保存 {0} 的编辑吗？|Save edits to {0} before closing?|閉じる前に {0} の編集を保存しますか？
关闭已同步 PDF 时提示更新阅读进度|Prompt to update progress when closing synced PDFs|同期済み PDF を閉じる際に読書位置の更新を確認
''')

rows(r'''
请输入权限密码：|Enter the permissions password:|権限パスワードを入力してください：
''')

rows(r'''
直线|Line|直線
方框|Rectangle|四角形
重置工具栏布局|Reset toolbar layout|ツールバーの配置をリセット
自动识别当前图片页文字|Automatically recognize scanned pages|スキャンページを自動認識
自动识别当前页|Recognizing current page|現在のページを認識中
自动 OCR 不可用，请检查识别语言包|Automatic OCR unavailable; check the language pack|自動 OCR が利用できません。言語パックをご確認ください
文字已就绪，可以选择或使用记号笔|Text ready: select or use the marker|文字を選択、またはマーカーを使用できます
拖动画亮线；靠近文字时自动对齐|Draw a highlight stroke; snap to nearby text|ドラッグしてハイライト。文字に自動整列
拖动绘制直线或方框|Drag to draw a line or rectangle|ドラッグして直線や四角形を描画
''')

rows(r'''
分页|Paged scrolling|ページ単位
适应页面高度|Fit page height|ページの高さに合わせる
''')

rows(r'''
宽度|Width|幅
''')

rows(r'''
停靠|Dock|ドッキング
浮动工具栏|Float toolbar|ツールバーをフローティング
收起或展开工具栏|Collapse or expand toolbars|ツールバーを折りたたむ／展開
''')

rows(r'''
开始|Home|ホーム
插入|Insert|挿入
绘图|Draw|描画
页面布局|Page Layout|ページレイアウト
审阅|Review|校閲
Office 深色|Office Dark|Office ダーク
''')

rows(r'''
工具属性|Tool properties|ツールのプロパティ
''')

rows(r'''
书签|Bookmarks|ブックマーク
添加书签|Add bookmark|ブックマークを追加
重命名书签|Rename bookmark|ブックマークの名前を変更
删除书签|Delete bookmark|ブックマークを削除
书签名称|Bookmark name|ブックマーク名
''')

rows(r'''
文档已改变，请重新打开注释|The document changed; reopen the comment|文書が変更されました。注釈を再度開いてください
删除签名|Delete signature|署名を削除
''')

rows(r'''
准备上传…|Preparing upload…|アップロードを準備中…
正在上传|Uploading|アップロード中
等待服务器确认…|Waiting for server confirmation…|サーバーの確認を待機中…
上传完成，服务器已确认|Upload complete, confirmed by server|アップロード完了、サーバー確認済み
上传失败|Upload failed|アップロード失敗
''')

rows(r'''
云端文件的本地缓存|Local cached copy of a cloud file|クラウドファイルのローカルキャッシュ
删除云端文件|Delete cloud file|クラウドファイルを削除
永久删除云端文件 {0}？本地缓存会保留。|Permanently delete cloud file {0}? Local cached copies will remain.|クラウドファイル {0} を完全に削除しますか？ローカルキャッシュは残ります。
云端文件已删除，本地缓存保留|Cloud file deleted; local cache retained|クラウドファイルを削除しました。ローカルキャッシュは保持されます
''')

rows(r'''
复制|Copy|コピー
''')

rows(r'''
删除标记|Delete markup|マークアップを削除
''')

rows(r'''
重做|Redo|やり直し
拖动页面|Hand tool|手のひらツール
''')

rows(r'''
Office 绿色|Office Colorful (Green)|Office カラフル（緑）
Office 白色|Office White|Office ホワイト
Office 深灰|Office Dark Gray|Office ダークグレー
Office 黑色|Office Black|Office ブラック
''')

rows(r'''
Cupertino 浅色|Cupertino Light|Cupertino ライト
Cupertino 深色|Cupertino Dark|Cupertino ダーク
你的 PDF，井然有序。|Your PDFs, beautifully in order.|PDF を、すっきり整理。
书库还是空的|Your library starts here|ここから始まるライブラリ
打开一份 PDF，阅读进度会自动保存在本机。|Open a PDF. Your reading progress stays on this device.|PDF を開くと、読書の進捗がこのデバイスに保存されます。
''')

rows(r'''
柔雾绿|Sage Mist|セージミスト
''')

rows(r'''
星标|Star|スター
星标文件|Starred|スター付き
添加星标|Add star|スターを付ける
取消星标|Remove star|スターを外す
查看全部|See all|すべて表示
还没有星标文件|No starred files yet|スター付きファイルはありません
点击文件旁的星星，常用 PDF 就会显示在这里。|Click a file's star to keep your favorite PDFs here.|ファイルのスターをクリックすると、よく使う PDF がここに表示されます。
点击打开；右上角星星可取消收藏。|Click to open; use the top-right star to remove it.|クリックして開く。右上のスターで解除できます。
上传会先保存当前编辑，包含书签、注释和签名。|Uploading first saves your current edits, including bookmarks, comments and signatures.|アップロード前に、ブックマーク、コメント、署名を含む編集内容を保存します。
无法保存当前编辑，云端上传已取消。|Current edits could not be saved. Cloud upload was cancelled.|編集内容を保存できなかったため、アップロードを中止しました。
''')

rows(r'''
登录|Sign in|ログイン
同步|Sync|同期
同步 PDF 文件|Sync PDF file|PDF ファイルを同期
仅同步进度和书签|Sync progress & bookmarks|進捗とブックマークのみ同期
智能同步|Smart sync|スマート同期
自动同步|Auto sync|自動同期
自动选择同步方式；没有变化时不上传。|Chooses the sync mode automatically; skips unchanged files.|同期方法を自動選択。変更がない場合はアップロードしません。
先保存当前编辑，再备份 PDF 内容、书签和阅读进度。|Saves edits, then backs up the PDF, bookmarks and reading progress.|編集を保存してから、PDF・ブックマーク・読書の進捗をバックアップします。
仅更新阅读位置和书签；云端 PDF 内容保持不变。|Updates reading position and bookmarks; leaves the cloud PDF unchanged.|読書位置とブックマークのみ更新。クラウドの PDF 内容は変更しません。
文件保存在应用专用空间，普通 Drive 网页文件列表中不可见。|Files use private app storage and do not appear in the normal Drive file list.|アプリ専用領域に保存され、通常の Drive ファイル一覧には表示されません。
云端书籍|Cloud books|クラウドの書籍
保存页码|Saved page|保存ページ
更新时间|Updated|更新日時
已保存同步文件夹名称|Sync folder name saved|同期フォルダー名を保存しました
可返回阅读或关闭此窗口；同步将在后台继续。|Return to reading or close this window; syncing continues in the background.|読書に戻るか、このウィンドウを閉じても、同期はバックグラウンドで続きます。
没有需要同步的变化|No changes to sync|同期する変更はありません
等待自动同步…|Waiting for auto sync…|自動同期を待機中…
正在后台同步 PDF 文件…|Syncing the PDF file in the background…|PDF ファイルをバックグラウンドで同期中…
正在后台同步进度和书签…|Syncing progress and bookmarks in the background…|進捗とブックマークをバックグラウンドで同期中…
首次同步需要上传 PDF 文件|The first sync needs to upload the PDF file|初回の同期では PDF ファイルのアップロードが必要です
已同步 PDF 文件|PDF file synced|PDF ファイルを同期しました
已同步进度和书签，云端 PDF 内容未改变|Progress and bookmarks synced; cloud PDF unchanged|進捗とブックマークを同期しました。クラウドの PDF 内容は変更していません
自动同步已关闭|Auto sync is off|自動同期はオフです
自动同步仅适用于已关联云端的文件|Auto sync applies only to linked cloud files|自動同期はクラウドに関連付けられたファイルのみ対象です
未登录|Signed out|ログアウト中
已登录|Signed in|ログイン済み
同步准备就绪|Ready to sync|同期の準備ができました
同步失败|Sync failed|同期に失敗しました
请先同步 PDF 文件，再仅同步进度和书签|Sync the PDF file first, then sync progress and bookmarks only|先に PDF ファイルを同期してから、進捗とブックマークのみを同期してください
''')

rows(r'''
正在等待 Google 登录…|Waiting for Google sign-in…|Google のログインを待機中…
已退出 Google Drive|Signed out of Google Drive|Google Drive からログアウトしました
正在刷新云端书库…|Refreshing cloud library…|クラウドライブラリを更新中…
没有更改，无需同步|No changes; already synced|変更はありません。同期済みです
云端同步在后台进行，可继续阅读。|Cloud sync runs in the background. You can keep reading.|同期はバックグラウンドで実行されます。読書を続けられます。
正在打开云端文件…|Opening cloud file…|クラウドファイルを開いています…
正在删除云端文件…|Deleting cloud file…|クラウドファイルを削除中…
云端同步就绪|Cloud sync is ready|クラウド同期の準備ができました
请先同步 PDF 文件，再同步进度和书签。|Sync the PDF file first, then sync progress and bookmarks.|先に PDF ファイルを同期してから、進捗とブックマークを同期してください。
页面结构已更改，请先同步 PDF 文件。|The page structure changed. Sync the PDF file first.|ページ構成が変更されました。先に PDF ファイルを同期してください。
云端文件已打开|Cloud file opened|クラウドファイルを開きました
同步完成|Sync complete|同期が完了しました
云端书库已更新|Cloud library refreshed|クラウドライブラリを更新しました
正在同步 PDF 文件…|Syncing PDF file…|PDF ファイルを同期中…
正在同步进度和书签…|Syncing progress and bookmarks…|進捗とブックマークを同期中…
云端同步|Cloud sync|クラウド同期
PDF 文件同步完成|PDF file sync complete|PDF ファイルの同期が完了しました
进度和书签同步完成|Progress and bookmarks synced|進捗とブックマークを同期しました
书签未应用|Bookmarks were not applied|ブックマークは適用されませんでした
云端书籍会显示在这里|Your cloud books appear here|クラウドの書籍がここに表示されます
登录后查看云端书籍|Sign in to view your cloud books|ログインしてクラウドの書籍を表示
云端文件已删除，请刷新书库。|The cloud file was deleted. Refresh the library.|クラウドファイルは削除されました。ライブラリを更新してください。
云端 PDF 已更新，请重新打开云端文件。|The cloud PDF changed. Reopen the cloud file.|クラウドの PDF が更新されました。ファイルを開き直してください。
同步并关闭|Sync and close|同期して閉じる
智能同步会检测更改；没有变化时直接关闭。|Smart sync checks for changes; closes directly if nothing changed.|スマート同期で変更を確認。変更がなければそのまま閉じます。
''')

rows(r'''
文件尚未打开，本地缓存已保留。|The file is not open yet; its local cache was retained.|ファイルはまだ開かれていません。ローカルキャッシュは保持されています。
当前文件：{0} · 第 {1} / {2} 页|Current file: {0} · Page {1} / {2}|現在のファイル：{0} · {1} / {2} ページ
自动同步已开启|Auto sync is on|自動同期はオンです
云端进度或书签数据无效|Invalid cloud progress or bookmark data|クラウドの進捗またはブックマークのデータが無効です
页面数量已改变，请先同步完整 PDF|The page count changed. Sync the full PDF first.|ページ数が変更されました。先に PDF 全体を同期してください
书签同步超过大小限制|Bookmark sync exceeds the size limit|ブックマーク同期のサイズ制限を超えています
输入 N 或分段页码，例如 1-3;4-6;7,9\\n每页一个文件时无需填写。|Enter N or page groups, such as 1-3;4-6;7,9.\\nLeave blank for one file per page.|N またはページ区切りを入力（例：1-3;4-6;7,9）。\\n1 ページずつの場合は空欄にしてください。
''')

rows(r'''
收起工具栏|Hide toolbar|ツールバーを隠す
展开工具栏|Show toolbar|ツールバーを表示
自动隐藏顶部工具栏|Auto-hide top toolbar|上部ツールバーを自動で隠す
自动隐藏设置…|Auto-hide settings…|自動非表示の設定…
无操作后隐藏|Hide after inactivity|操作がない場合に隠す
秒（默认 3 秒）|seconds (default: 3)|秒（既定：3秒）
点击左上角展开工具栏；浮动工具栏保持可见。|Use the top-left button to show the toolbar. Floating toolbars stay visible.|左上のボタンで表示できます。フローティングツールバーは表示されたままです。
请输入 1 到 3600 秒|Enter a delay from 1 to 3600 seconds|1〜3600秒を入力してください
''')

rows(r'''
启动时恢复上次打开的所有文件|Reopen all previous files on startup|起動時に前回開いていたすべてのファイルを復元
已跳过 {0} 个无法恢复的文件|Skipped {0} files that could not be restored|復元できない {0} 件のファイルをスキップしました
未登录，文件保持打开；登录后可重试关闭。|Not signed in; files remain open. Sign in and try closing again.|未ログインのため、ファイルを開いたままにします。ログイン後にもう一度閉じてください。
另存为|Save as|名前を付けて保存
''')

rows(r'''
已开启自动同步，关闭时不再询问|Auto sync is on; close without asking|自動同期がオンのため、閉じる際に確認しません
''')

rows(r"""
编辑 PDF|Edit PDF|PDF を編集
添加文本|Add text|テキストを追加
添加图像|Add image|画像を追加
链接|Link|リンク
裁剪页面|Crop pages|ページをトリミング
页眉和页脚|Header & footer|ヘッダーとフッター
水印|Watermark|透かし
更多|More|その他
关闭|Close|閉じる
格式|Format|書式
对象|Object|オブジェクト
颜色|Color|色
字号|Font size|フォントサイズ
粗体|Bold|太字
斜体|Italic|斜体
下划线|Underline|下線
左对齐|Align left|左揃え
居中|Center|中央揃え
右对齐|Align right|右揃え
两端对齐|Justify|両端揃え
向左旋转|Rotate left|左に回転
向右旋转|Rotate right|右に回転
水平翻转|Flip horizontally|左右反転
垂直翻转|Flip vertically|上下反転
替换图像|Replace image|画像を置換
显示外框|Show bounding boxes|境界線を表示
单击文字即可修改，按 Esc 完成。编辑后的文字用所选字体重新写入；电脑上没有原字体时会换成相近字体。|Click text to edit it; press Esc when done. Edited text is rewritten in the chosen font; if the original font is not installed, a similar one is used.|テキストをクリックして編集し、Esc で確定します。編集したテキストは選択したフォントで書き直されます。元のフォントがない場合は近いフォントを使用します。
单击文字直接修改；拖动对象移动，拖动角点缩放；Delete 删除所选对象|Click text to edit it; drag objects to move, drag corners to resize; Delete removes the selection|テキストをクリックして編集、ドラッグで移動、角のドラッグで拡大縮小、Delete で選択を削除
单击页面添加一行文字，或拖出文本框自动换行|Click to add a line of text, or drag a box for wrapped text|クリックで 1 行のテキスト、ドラッグで折り返しテキストボックスを追加
单击放置图片，或拖出放置区域|Click to place the image, or drag the area to fill|クリックで画像を配置、またはドラッグで領域を指定
拖出链接区域|Drag the area for the link|リンク領域をドラッグしてください
拖出要保留的页面区域|Drag the part of the page to keep|残すページ領域をドラッグしてください
插入空白页|Insert blank page|空白ページを挿入
图片|Images|画像
编辑文字|Edit text|テキストを編集
文字：|Text:|テキスト：
添加链接|Add link|リンクを追加
网址（https://…）或页码：|Web address (https://…) or page number:|Web アドレス（https://…）またはページ番号：
已添加链接|Link added|リンクを追加しました
将裁剪应用到所有页面？\n“是”= 所有页面，“否”= 仅当前页|Apply the crop to all pages?\nYes = all pages, No = this page only|すべてのページをトリミングしますか？\nはい = すべてのページ、いいえ = このページのみ
页眉|Header|ヘッダー
页脚|Footer|フッター
边距|Margin|余白
对齐|Alignment|配置
应用|Apply|適用
{page} 为页码，{pages} 为总页数|{page} is the page number, {pages} the page count|{page} はページ番号、{pages} は総ページ数
不透明度 %|Opacity %|不透明度 %
角度|Angle|角度
机密|CONFIDENTIAL|社外秘
请输入水印文字|Enter watermark text|透かしのテキストを入力してください
字号必须是 1–500 之间的数字|Font size must be a number from 1 to 500|フォントサイズは 1～500 の数値で指定してください
页面对象已变化，请重试|The page changed; try again|ページが変更されました。再試行してください
无法写入页面内容|Could not write the page content|ページ内容を書き込めません
检查更新…|Check for updates…|更新を確認…
检查更新|Check for updates|更新の確認
自动检查更新（GitHub）|Check for updates automatically (GitHub)|更新を自動で確認（GitHub）
无法连接 GitHub，请检查网络后重试。|Could not reach GitHub. Check your connection and try again.|GitHub に接続できません。ネットワークを確認して再試行してください。
当前版本 {0}|Current version {0}|現在のバージョン {0}
GitHub 上还没有发布的版本。|No release has been published on GitHub yet.|GitHub にはまだリリースがありません。
发现新版本 {0}|Version {0} is available|新しいバージョン {0} があります
已是最新版本（{0}）|You have the latest version ({0})|最新バージョンです（{0}）
便携版不能自动升级，请从发布页下载新的便携版。|The portable edition cannot upgrade itself. Download the new portable edition from the release page.|ポータブル版は自動更新できません。リリースページから新しいポータブル版をダウンロードしてください。
MSI 安装版不能自动升级。请在 Windows 设置中卸载 MSI 版，再从发布页下载 EXE 安装程序。|The MSI edition cannot upgrade itself. Uninstall it in Windows Settings, then install the EXE setup from the release page.|MSI 版は自動更新できません。Windows の設定でアンインストールし、リリースページから EXE インストーラーを入手してください。
当前从源码运行，请用 git pull 更新。|Running from source: update with git pull.|ソースから実行中です。git pull で更新してください。
这个版本没有安装程序，请打开发布页查看。|This release has no installer; see the release page.|このリリースにはインストーラーがありません。リリースページをご覧ください。
正在下载 {0:.1f} / {1:.1f} MB|Downloading {0:.1f} / {1:.1f} MB|ダウンロード中 {0:.1f} / {1:.1f} MB
立即升级|Upgrade now|今すぐ更新
以后再说|Later|後で
跳过此版本|Skip this version|このバージョンをスキップ
GitHub 发布页|GitHub releases|GitHub リリース
安装包已下载。保存修改后再次点击“立即升级”即可安装。|The installer is downloaded. Save your changes, then click Upgrade now again to install.|インストーラーをダウンロードしました。変更を保存してから、もう一度「今すぐ更新」を押してください。
无法识别的新版本号|Unrecognized release version|リリースのバージョンを認識できません
下载不完整，请重试|Download incomplete; try again|ダウンロードが不完全です。再試行してください
安装包校验失败（SHA-256 不一致），已删除|Installer check failed (SHA-256 mismatch); the download was deleted|インストーラーの検証に失敗しました（SHA-256 不一致）。削除しました
""")

rows(r'''
查找|Find|検索
上一个匹配 (Shift+Enter)|Previous match (Shift+Enter)|前の一致 (Shift+Enter)
下一个匹配 (Enter)|Next match (Enter)|次の一致 (Enter)
区分大小写|Match case|大文字と小文字を区別
关闭查找 (Esc)|Close find (Esc)|検索を閉じる (Esc)
正在查找…|Searching…|検索中…
已找到 {0} 处 · 正在查找 {1}/{2} 页|{0} found · searching page {1}/{2}|{0} 件 · {1}/{2} ページを検索中
未找到。扫描 PDF 请先运行 OCR。|No matches. Run OCR first for scanned PDFs.|見つかりません。スキャン PDF は先に OCR を実行してください。
共 {0} 处|{0} matches|{0} 件
第 {0} / {1} 处|{0} of {1}|{0} / {1} 件
转到第 {0} 页|Go to page {0}|{0} ページへ移動
链接目标无效|This link has no valid target|リンク先が無効です
为安全起见，不打开此类链接：|For safety, this kind of link is not opened:|安全のため、この種類のリンクは開きません：
打开链接|Open link|リンクを開く
在浏览器中打开此链接？|Open this link in your browser?|このリンクをブラウザーで開きますか？
（找不到目标页）|(target page not found)|（リンク先のページがありません）
不支持的链接动作|Unsupported link action|未対応のリンク動作
检查文档链接|Check document links|文書内リンクを確認
链接目标|Link target|リンク先
正常|OK|正常
失效|Broken|リンク切れ
未检查（网页）|Not checked (web)|未確認（Web）
已拦截（不安全或不支持）|Blocked (unsafe or unsupported)|ブロック（安全でない／未対応）
检查中…|Checking…|確認中…
共 {0} 个链接 · 失效 {1} · 未检查 {2}|{0} links · {1} broken · {2} not checked|リンク {0} 件 · リンク切れ {1} · 未確認 {2}
将连接 {0} 个网址以确认是否可访问。这些网站会看到你的 IP 地址。继续吗？|This connects to {0} web addresses to see whether they respond. Those sites will see your IP address. Continue?|{0} 件の Web アドレスに接続して応答を確認します。接続先には IP アドレスが伝わります。続行しますか？
联网检查网页链接|Check web links online|Web リンクをオンラインで確認
双击一行可跳到链接所在页。|Double-click a row to go to the page with that link.|行をダブルクリックするとリンクのあるページへ移動します。
此文档没有链接。|This document has no links.|この文書にリンクはありません。
返回上一位置|Back to previous position|前の位置に戻る
夜间阅读（页面反色）|Night reading (invert pages)|夜間モード（ページを反転）
“{0}”上读到第 {1} 页（{2}）|"{0}" reached page {1} ({2})|「{0}」で {1} ページまで読みました（{2}）
另一台设备|Another device|別のデバイス
忽略|Dismiss|無視
跳转到该位置|Go to that position|その位置へ移動
已跳转到第 {0} 页|Moved to page {0}|{0} ページへ移動しました
选择阅读进度同步文件夹|Choose the reading-progress sync folder|読書位置の同期フォルダーを選択
同步文件夹不存在或无法访问|The sync folder does not exist or cannot be accessed|同期フォルダーが存在しないか、アクセスできません
阅读进度将同步到：{0}|Reading progress will sync to: {0}|読書位置の同期先：{0}
已停用进度同步文件夹|Progress folder sync is off|同期フォルダーを無効にしました
阅读进度同步文件夹|Reading-progress sync folder|読書位置の同期フォルダー
阅读进度同步文件夹…|Reading-progress sync folder…|読書位置の同期フォルダー…
在每台设备上选择同一个 OneDrive／Dropbox／iCloud 等同步文件夹，即可免登录同步阅读页码。只写入很小的进度文件，不上传 PDF。|Choose the same OneDrive, Dropbox, iCloud or other synced folder on every device to share your reading position without signing in. Only a tiny progress file is written; PDFs are not uploaded.|すべてのデバイスで同じ OneDrive／Dropbox／iCloud などの同期フォルダーを選ぶと、サインインなしで読書位置を共有できます。小さな進捗ファイルだけを書き込み、PDF はアップロードしません。
选择…|Choose…|選択…
停用|Turn off|無効にする
''')

rows(r'''
导出内容|What to export|書き出す内容
当前页为 PNG 图片（第 {0} 页）|Current page as a PNG image (page {0})|現在のページを PNG 画像に（{0} ページ）
所有页面为 PNG 图片（每页一个文件）|Every page as PNG images (one file per page)|全ページを PNG 画像に（1 ページ 1 ファイル）
全部文字为 TXT 文本|All text as a TXT file|すべての文字を TXT ファイルに
图片清晰度|Image sharpness|画像の精細さ
标准（96 DPI）|Standard (96 DPI)|標準（96 DPI）
清晰（144 DPI）|Sharp (144 DPI)|高精細（144 DPI）
打印（300 DPI）|Print (300 DPI)|印刷用（300 DPI）
已导出：{0}|Exported: {0}|書き出しました：{0}
选择图片保存目录|Choose a folder for the images|画像の保存先フォルダーを選択
正在导出第 {0} / {1} 页|Exporting page {0} of {1}|{0} / {1} ページを書き出し中
已导出 {0} 张图片|Exported {0} images|{0} 枚の画像を書き出しました
已导出，但此 PDF 没有可提取的文字；扫描件请先运行 OCR。|Exported, but this PDF has no extractable text. Run OCR first for scans.|書き出しましたが、この PDF に抽出できる文字はありません。スキャンは先に OCR を実行してください。
导出…|Export…|書き出し…
可转换的文件|Convertible files|変換できるファイル
文本|Text|テキスト
所有文件|All files|すべてのファイル
已退出当前工具|Tool put away|ツールを終了しました
Windows 未安装 {0} 的文字识别语言包。请在“设置 > 时间和语言 > 语言和区域”中添加该语言并勾选“光学字符识别”。|Windows has no text-recognition pack for {0}. Add that language under Settings > Time & language > Language & region and tick Optical character recognition.|Windows に {0} の文字認識言語パックがありません。「設定 > 時刻と言語 > 言語と地域」でその言語を追加し、「光学式文字認識」を選択してください。
文字识别失败：|Text recognition failed: |文字認識に失敗しました：
识别语言（仅列出本机已安装的语言包）|Recognition language (installed packs only)|認識言語（インストール済みのパックのみ）
识别语言|Recognition language|認識言語
手写签名|Draw a signature|手書き署名
在下方用鼠标或触控笔签名，然后点击“使用签名”并在页面上点击放置。|Sign below with the mouse or a pen, choose Use signature, then click the page to place it.|下にマウスかペンで署名し、「署名を使用」を選んでからページをクリックして配置します。
''')

rows(r'''
版本 {0}|Version {0}|バージョン {0}
免费的本地 PDF 阅读与编辑工具|A free PDF reader and editor that works on your own PC|自分の PC で動く無料の PDF リーダー兼エディター
MIT 开源许可证，可免费使用、修改和分发|MIT open-source licence: free to use, change and share|MIT オープンソースライセンス：無料で使用・変更・配布できます
文档只在本机处理；云同步需你主动登录后才会启用|Documents stay on this PC. Cloud sync starts only after you sign in.|文書はこの PC 内で処理されます。クラウド同期はサインイン後にのみ有効になります。
许可证|Licence|ライセンス
隐私|Privacy|プライバシー
组件|Components|コンポーネント
版权|Copyright|著作権
项目主页|Project page|プロジェクトページ
第三方声明|Third-party notices|サードパーティの通知
未找到许可证文件。|The licence file was not found.|ライセンスファイルが見つかりません。
''')

rows(r'''
高亮|Highlight|ハイライト
文字|Text|テキスト
画笔|Marker|マーカー
沿文字逐行高亮|Highlight text line by line|テキストを行ごとにハイライト
自由涂画，适合图片和扫描件|Draw freely: for pictures and scans|自由に描く：画像やスキャン向け
''')

rows(r'''
合并 PDF|Merge PDFs|PDF を結合
按下面的顺序合成一个新文件，原文件不会被修改。可拖动行调整顺序。|The files are joined in this order into a new file; the originals are not changed. Drag a row to reorder.|この順序で新しいファイルに結合します。元のファイルは変更されません。行をドラッグして並べ替えられます。
点击“添加文件…”选择要合并的 PDF|Choose Add files… to pick the PDFs to merge|「ファイルを追加…」で結合する PDF を選びます
共 {0} 个文件 · {1} 页|{0} files · {1} pages|{0} ファイル · {1} ページ
此 PDF 的权限不允许合并页面|This PDF's permissions do not allow its pages to be merged|この PDF の権限ではページを結合できません
以下文件无法添加：|These files could not be added:|次のファイルは追加できませんでした：
选择要合并的 PDF|Choose PDFs to merge|結合する PDF を選択
请至少添加两个 PDF|Add at least two PDFs|PDF を 2 つ以上追加してください
这个文件正在阅读器中打开，请换一个文件名保存。|That file is open in the reader. Save under a different name.|そのファイルはリーダーで開いています。別の名前で保存してください。
已合并 {0} 个文件，共 {1} 页：{2}|Merged {0} files, {1} pages: {2}|{0} ファイル、{1} ページを結合しました：{2}
添加文件…|Add files…|ファイルを追加…
上移|Move up|上へ
下移|Move down|下へ
移除|Remove|削除
清空|Clear|すべて削除
合并并保存…|Merge and save…|結合して保存…
（当前文档）|(open document)|（開いている文書）
''')

rows(r'''
按文件名排序|Sort by name|名前順に並べ替え
''')

rows(r'''
数字按大小排序：2 排在 10 前面。再点一次倒序。|Numbers sort by value: 2 comes before 10. Choose again for the reverse order.|数字は値の順：2 は 10 の前。もう一度選ぶと逆順になります。
''')

rows(r'''
工具栏|Toolbars|ツールバー
请先同步完整 PDF，再同步进度和书签|Sync the full PDF first, then sync progress and bookmarks|先に PDF 全体を同期してから、進捗としおりを同期してください
''')

rows(r'''
这是 Microsoft Store 版本，由商店自动更新。|This is the Microsoft Store version; the Store keeps it up to date.|Microsoft Store 版です。更新はストアが行います。
''')

rows(r'''
功能介绍|Welcome tour|機能紹介
欢迎使用 Navo PDF Reader & Editor|Welcome to Navo PDF Reader & Editor|Navo PDF Reader & Editor へようこそ
开始使用|Get started|はじめる
下一步|Next|次へ
跳过|Skip|スキップ
在线帮助：每个功能在哪里、怎么用|Online help: where each tool is and how to use it|オンラインヘルプ：各機能の場所と使い方
翻页与导航|Turn pages and find your place|ページ移動
左侧是页面和书签列表，上方的按钮用来翻页和缩放。Ctrl+F 查找文字，Ctrl+G 跳到指定页。|Pages and bookmarks are listed on the left; the buttons above turn pages and zoom. Ctrl+F finds text and Ctrl+G goes to a page number.|左にページとしおりの一覧、上のボタンでページ移動と拡大縮小。Ctrl+F で検索、Ctrl+G で指定ページへ移動します。
右侧工具栏|The tools panel on the right|右側のツールパネル
常用工具都在这里：编辑、签名、导出、组织页面、OCR、加密。先点工具，再到页面上操作，Ctrl+S 保存。|The everyday tools are here: edit, sign, export, organize pages, OCR and protect. Click a tool, then work on the page. Ctrl+S saves.|よく使うツールはここにあります：編集、署名、書き出し、ページ整理、OCR、保護。ツールを選んでからページ上で操作し、Ctrl+S で保存します。
高亮与批注|Highlight and comment|ハイライトと注釈
点右侧的“区域高亮”，在文字上拖动就能标记；“注释”可以在页面上写批注。点中一个标记后按 Delete 删除。|Choose Highlight on the right and drag over text to mark it; Comment adds a note on the page. Click a mark and press Delete to remove it.|右のハイライトを選び、文字の上をドラッグして印を付けます。注釈ではページにメモを書けます。印をクリックして Delete で消せます。
合并多个 PDF|Merge several PDFs|複数の PDF を結合
打开“工具”菜单里的“合并文件”，添加文件，拖动调整顺序，再点“合并并保存”。原文件不会被改动。|Open Tools > Merge PDFs, add files, drag them into order, then choose Merge and save. The original files are not changed.|ツール メニューの「PDF を結合…」を開き、ファイルを追加してドラッグで並べ替え、「結合して保存」を押します。元のファイルは変わりません。
更换主题|Change the theme|テーマを変える
“视图”菜单的“主题”里有九种主题和自定义颜色。Ctrl+Shift+N 切换夜间阅读。|View > Theme has nine themes and custom colors. Ctrl+Shift+N switches night reading on and off.|表示 メニューの「テーマ」に 9 種類のテーマと自分の配色があります。Ctrl+Shift+N で夜間モードを切り替えます。
云端书库（可选）|Cloud library (optional)|クラウドライブラリ（任意）
''')

rows(r'''
在线帮助|Online help|オンラインヘルプ
''')

rows(r'''
编辑文字和图片|Edit text and images|文字と画像を編集
点右侧的“编辑工具”，文字和图片会出现虚线框。点文字直接修改，右边的格式面板可以改字体、字号和颜色。改完退出编辑并按 Ctrl+S 保存。|Choose Edit PDF on the right; dotted boxes appear around text and images. Click text to change it, and use the Format panel on the right for font, size and color. Leave edit mode and press Ctrl+S to save.|右の「PDF を編集」を選ぶと、文字と画像が点線で囲まれます。文字をクリックして直接修正し、右の書式パネルでフォント、サイズ、色を変えます。編集を終えたら Ctrl+S で保存します。
手写签名|Sign by hand|手書きで署名
点右侧的“填写和签名”，用鼠标或触控笔写下签名，点“使用签名”，再到页面上点一下放置。“保存签名”可以留着下次直接用。|Choose Fill & sign on the right, draw your signature with the mouse or a pen, choose Use signature, then click the page to place it. Save signature keeps it for next time.|右の「入力と署名」を選び、マウスかペンで署名を書いて「署名を使用」を押し、ページをクリックして配置します。「署名を保存」で次回も使えます。
拆分 PDF|Split a PDF|PDF を分割する
打开“工具”菜单里的“分割 PDF”，选择每页一个文件、每 N 页一个文件或自定义分段，再点“选择目录并分割”。原文件会保留。|Open Tools > Split PDF, choose one file per page, every N pages or your own page groups, then Choose folder and split. The original file is kept.|ツール メニューの「PDF を分割」を開き、1 ページごと、N ページごと、または任意の範囲を選んで、保存先を選んで分割します。元のファイルは残ります。
点右上角“智能同步”旁的小箭头，选“云端书库”（“工具”菜单里也有），再点“登录”，浏览器会打开 Google 的登录页。之后点“智能同步”，同步过的书就能在另一台电脑上接着读。不登录也能使用全部本地功能。|Click the small arrow beside Smart sync at the top right and choose Cloud library (it is also in the Tools menu), then Sign in; your browser opens Google's sign-in page. After that, Smart sync lets you continue a book on another computer. Everything else works without signing in.|右上の「スマート同期」の横の矢印から「クラウドライブラリ」を開き（ツール メニューにもあります）、「ログイン」を押すとブラウザーで Google のログインページが開きます。その後は「スマート同期」で別のパソコンでも続きを読めます。ログインしなくても他の機能はすべて使えます。
''')

rows(r'''
数字证书签名|Sign with a certificate|証明書で署名
数字签名|Digital signatures|デジタル署名
查看数字签名|View digital signatures|デジタル署名を表示
用证书签名后，任何人都能验证签名人，以及文档在签名后有没有被改动。|A certificate signature lets anyone check who signed and whether the document changed afterwards.|証明書で署名すると、署名者と、署名後に文書が変更されていないかを誰でも確認できます。
证书文件（.pfx / .p12）|Certificate file (.pfx / .p12)|証明書ファイル（.pfx / .p12）
证书文件|Certificate files|証明書ファイル
浏览…|Browse…|参照…
证书密码|Certificate password|証明書のパスワード
确认证书密码|Confirm certificate password|証明書のパスワード（確認）
没有证书？创建自签名证书…|No certificate? Create a self-signed one…|証明書がない場合：自己署名証明書を作成…
创建自签名证书|Create a self-signed certificate|自己署名証明書を作成
签名原因（可选）|Reason for signing (optional)|署名の理由（任意）
签名外观|Appearance|外観
仅文字|Text only|文字のみ
可以选择已保存的手写签名，和签名人、日期一起显示。|Choose a saved handwritten signature to show beside the signer and date.|保存済みの手書き署名を選ぶと、署名者と日付の横に表示されます。
请先选择证书文件|Choose a certificate file first|先に証明書ファイルを選択してください
点击页面放置数字签名|Click the page to place the signature|ページをクリックして署名を配置
选择位置并签名|Choose position and sign|位置を選んで署名
自签名证书能证明文档在签名后没有被改动。其他 PDF 软件会提示签名人身份未经验证；需要验证身份时，请使用证书机构签发的证书。|A self-signed certificate proves the document has not changed since signing. Other PDF software will say the signer's identity is not verified; for a verified identity, use a certificate issued by a certificate authority.|自己署名証明書は、署名後に文書が変更されていないことを証明します。他の PDF ソフトでは署名者の身元が未確認と表示されます。身元の確認が必要な場合は、認証局が発行した証明書を使用してください。
姓名|Name|氏名
电子邮件（可选）|Email (optional)|メール（任意）
组织（可选）|Organization (optional)|組織（任意）
请填写姓名|Enter a name|氏名を入力してください
请为证书设置密码|Set a password for the certificate|証明書のパスワードを設定してください
创建并保存证书|Create and save certificate|証明書を作成して保存
证书已保存。请保管好这个文件和密码：丢失后无法再用同一身份签名。|Certificate saved. Keep this file and its password safe: without them you cannot sign with the same identity again.|証明書を保存しました。このファイルとパスワードは大切に保管してください。失うと同じ身元で署名できなくなります。
数字签名：{0}|Digitally signed by {0}|デジタル署名：{0}
日期：{0}|Date: {0}|日付：{0}
原因：{0}|Reason: {0}|理由：{0}
这个文档已有数字签名，而且有未保存的修改。继续签名会使原有签名失效。|This document is already signed and has unsaved changes. Signing now will invalidate the existing signatures.|この文書には既にデジタル署名があり、未保存の変更があります。このまま署名すると既存の署名が無効になります。
请把签名后的文件另存为新文件|Save the signed document as a new file|署名した文書は新しいファイルとして保存してください
正在签名…|Signing…|署名しています…
已签名并保存：{0}|Signed and saved: {0}|署名して保存しました：{0}
这个文档没有数字签名。|This document has no digital signatures.|この文書にデジタル署名はありません。
下面是已保存文件的签名状态；当前有未保存的修改。|This is the status of the saved file; there are unsaved changes.|保存済みファイルの署名状態です。未保存の変更があります。
未知签名人|Unknown signer|不明な署名者
有效：签名后文档未被修改|Valid: the document has not changed since it was signed|有効：署名後に文書は変更されていません
有效：签名后只添加了签名、表单内容或批注|Valid: only signatures, form entries or comments were added after signing|有効：署名後に追加されたのは署名、フォーム入力、注釈のみです
无效：文档在签名后被修改，或签名已损坏|Invalid: the document was changed after signing, or the signature is damaged|無効：署名後に文書が変更されたか、署名が破損しています
身份：证书受 Windows 信任|Identity: the certificate is trusted by Windows|身元：証明書は Windows に信頼されています
身份：未经验证（自签名证书或未知颁发者）|Identity: not verified (self-signed or unknown issuer)|身元：未確認（自己署名または不明な発行者）
签名时间：{0}（来自签名人电脑的时钟）|Signed: {0} (from the signer's computer clock)|署名日時：{0}（署名者のパソコンの時計）
这个文档带有数字签名。保存修改会使签名失效。要继续保存吗？|This document is digitally signed. Saving changes will invalidate the signature. Save anyway?|この文書にはデジタル署名があります。変更を保存すると署名が無効になります。保存しますか？
此文档带有数字签名。可在“签名”菜单中查看。|This document is digitally signed. See the Sign menu.|この文書にはデジタル署名があります。「署名」メニューで確認できます。
无法打开证书文件；请检查文件和密码|Could not open the certificate file; check the file and password|証明書ファイルを開けません。ファイルとパスワードを確認してください
证书不在有效期内|The certificate is outside its validity period|証明書は有効期間外です
无法为这个加密文件签名；请先去掉加密|Could not sign this encrypted file; remove encryption first|この暗号化ファイルには署名できません。先に暗号化を解除してください
''')
