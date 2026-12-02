import hashlib
import http.client
import json
import logging
import os
import threading
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn
from urllib.parse import parse_qs, unquote, urlsplit

import sublime
import sublime_plugin


LOGGER = logging.getLogger(__name__)
PACKAGE_NAME = __package__.split('.')[0]
SERVER_HOST = '127.0.0.1'
SERVER_PORT = 0
SNAPSHOT_ATTEMPTS = 3
ASSETS = {
    'index.html': ('web/index.html', 'text/html; charset=utf-8'),
    'app.js': ('web/app.js', 'text/javascript; charset=utf-8'),
    'style.css': ('web/style.css', 'text/css; charset=utf-8'),
    'vendor/marked.umd.js': ('web/vendor/marked.umd.js', 'text/javascript; charset=utf-8'),
    'vendor/mermaid.min.js': ('web/vendor/mermaid.min.js', 'text/javascript; charset=utf-8'),
    'vendor/purify.min.js': ('web/vendor/purify.min.js', 'text/javascript; charset=utf-8'),
}
IMAGE_TYPES = {
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.gif': 'image/gif',
    '.webp': 'image/webp',
    '.svg': 'image/svg+xml',
    '.bmp': 'image/bmp',
}
CONTENT_SECURITY_POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: http: https:; font-src 'self' data:; "
    "connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
)


class PreviewError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


class PreviewState:
    def __init__(self):
        self._lock = threading.RLock()
        self._sessions = {}
        self._view_tokens = {}
        self._assets = {}

    def register(self, view):
        with self._lock:
            view_id = view.id()
            token = self._view_tokens.get(view_id)
            if token is None:
                token = uuid.uuid4().hex
                self._view_tokens[view_id] = token
                self._sessions[token] = view
            return token

    def remove(self, view):
        with self._lock:
            token = self._view_tokens.pop(view.id(), None)
            if token is not None:
                self._sessions.pop(token, None)

    def get_view(self, token):
        with self._lock:
            view = self._sessions.get(token)
        if view is None or not view.is_valid() or view.window() is None:
            raise PreviewError(http.client.NOT_FOUND, '源文件已关闭，请在 Sublime Text 中重新打开预览。')
        return view

    def get_asset(self, name):
        asset = ASSETS.get(name)
        if asset is None:
            raise PreviewError(http.client.NOT_FOUND, '资源不存在。')
        with self._lock:
            content = self._assets.get(name)
            if content is None:
                resource_path = 'Packages/{}/{}'.format(PACKAGE_NAME, asset[0])
                content = bytes(sublime.load_binary_resource(resource_path))
                self._assets[name] = content
        return content, asset[1]

    def snapshot(self, token):
        view = self.get_view(token)
        for attempt in range(SNAPSHOT_ATTEMPTS):
            before = view.change_count()
            content = view.substr(sublime.Region(0, view.size()))
            if before == view.change_count():
                break
        else:
            raise PreviewError(http.client.SERVICE_UNAVAILABLE, '文档正在变化，请稍后重试。')
        file_name = view.file_name()
        name = view.name() or (os.path.basename(file_name) if file_name else '未命名 Markdown')
        version = hashlib.sha256(content.encode('utf-8')).hexdigest()
        return {'name': name, 'content': content, 'version': version}

    def image(self, token, source):
        view = self.get_view(token)
        file_name = view.file_name()
        if not file_name:
            raise PreviewError(http.client.NOT_FOUND, '未保存的文档无法解析相对图片路径。')
        source = unquote(source)
        if not source or '\x00' in source:
            raise PreviewError(http.client.BAD_REQUEST, '图片路径无效。')
        image_path = os.path.abspath(os.path.join(os.path.dirname(file_name), source))
        content_type = IMAGE_TYPES.get(os.path.splitext(image_path)[1].lower())
        if content_type is None:
            raise PreviewError(http.client.BAD_REQUEST, '不支持该图片格式。')
        try:
            with open(image_path, 'rb') as image_file:
                return image_file.read(), content_type
        except (OSError, ValueError):
            raise PreviewError(http.client.NOT_FOUND, '图片不存在或无法读取。')


class PreviewHttpServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True

    def __init__(self, state):
        self.state = state
        super().__init__((SERVER_HOST, SERVER_PORT), PreviewRequestHandler)


class PreviewRequestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            request = urlsplit(self.path)
            path = request.path
            if path.startswith('/assets/'):
                content, content_type = self.server.state.get_asset(path[len('/assets/'):])
                self.respond(http.client.OK, content, content_type)
                return

            parts = path.strip('/').split('/')
            if len(parts) == 2 and parts[0] == 'preview':
                self.server.state.get_view(parts[1])
                content, content_type = self.server.state.get_asset('index.html')
                self.respond(http.client.OK, content, content_type)
                return

            if len(parts) == 3 and parts[0] == 'api':
                token = parts[1]
                query = parse_qs(request.query, keep_blank_values=True)
                if parts[2] == 'document':
                    snapshot = self.server.state.snapshot(token)
                    if query.get('version', [''])[0] == snapshot['version']:
                        snapshot.pop('content')
                    self.respond_json(http.client.OK, snapshot)
                    return
                if parts[2] == 'image':
                    content, content_type = self.server.state.image(token, query.get('src', [''])[0])
                    self.respond(http.client.OK, content, content_type)
                    return
            raise PreviewError(http.client.NOT_FOUND, '请求的内容不存在。')
        except PreviewError as error:
            self.respond_json(error.status, {'error': error.message})
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            LOGGER.exception('Markdown Focus Preview 请求处理失败')
            self.respond_json(http.client.INTERNAL_SERVER_ERROR, {'error': '预览服务发生错误，请查看 Sublime Text 控制台。'})

    def respond_json(self, status, payload):
        content = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        self.respond(status, content, 'application/json; charset=utf-8')

    def respond(self, status, content, content_type):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(content)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', CONTENT_SECURITY_POLICY)
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, format_string, *args):
        pass


class PreviewService:
    def __init__(self):
        self.state = PreviewState()
        self.server = PreviewHttpServer(self.state)
        self.thread = threading.Thread(target=self.server.serve_forever, name='MarkdownFocusPreview')
        self.thread.daemon = True
        self.thread.start()

    def open(self, view):
        token = self.state.register(view)
        return 'http://{}:{}/preview/{}'.format(SERVER_HOST, self.server.server_address[1], token)

    def close(self):
        self.server.shutdown()
        self.server.server_close()


_service = None
_service_lock = threading.RLock()


def get_service():
    global _service
    with _service_lock:
        if _service is None:
            _service = PreviewService()
        return _service


def plugin_unloaded():
    global _service
    with _service_lock:
        service = _service
        _service = None
    if service is not None:
        service.close()


class MarkdownFocusPreviewCommand(sublime_plugin.WindowCommand):
    def is_enabled(self):
        return self.window.active_view() is not None

    def run(self):
        view = self.window.active_view()
        if view is None:
            sublime.error_message('请先打开要预览的 Markdown 文档。')
            return
        try:
            url = get_service().open(view)
            if not webbrowser.open(url, new=2):
                sublime.error_message('无法打开浏览器，请检查系统默认浏览器设置。')
        except Exception:
            LOGGER.exception('Markdown Focus Preview 启动失败，文档标识：%s', view.id())
            sublime.error_message('无法启动 Markdown 预览，请查看 Sublime Text 控制台。')


class MarkdownFocusPreviewEvents(sublime_plugin.EventListener):
    def on_close(self, view):
        with _service_lock:
            service = _service
        if service is not None:
            service.state.remove(view)
