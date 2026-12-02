(() => {
    'use strict';

    const preview = document.getElementById('preview');
    const filename = document.getElementById('filename');
    const status = document.getElementById('status');
    const token = window.location.pathname.split('/').filter(Boolean).pop();
    const apiPath = '/api/' + encodeURIComponent(token);
    let renderedVersion = '';
    let refreshInProgress = false;
    let refreshPending = false;
    let generation = 0;

    function escapeHtml(value) {
        return value.replace(/[&<>"']/g, (character) => ({
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#39;',
        }[character]));
    }

    const renderer = new marked.Renderer();
    const renderCode = renderer.code.bind(renderer);
    renderer.code = (codeToken) => {
        const language = (codeToken.lang || '').trim().split(/\s+/)[0].toLowerCase();
        if (language === 'mermaid') {
            return '<div class="diagram"><pre class="diagram__source">' +
                escapeHtml(codeToken.text) + '</pre></div>';
        }
        return renderCode(codeToken);
    };
    marked.use({ renderer, gfm: true });
    mermaid.initialize({
        startOnLoad: false,
        securityLevel: 'strict',
        theme: 'default',
        fontFamily: 'system-ui, "Microsoft YaHei", sans-serif',
        suppressErrorRendering: true,
    });

    function prepareImages(fragment) {
        fragment.querySelectorAll('img').forEach((image) => {
            const source = image.getAttribute('src') || '';
            image.removeAttribute('srcset');
            if (!source || /^(?:https?:|data:)/i.test(source)) {
                return;
            }
            if (/^[a-z][a-z0-9+.-]*:/i.test(source) && !/^[a-z]:[\\/]/i.test(source)) {
                image.removeAttribute('src');
                return;
            }
            image.setAttribute('src', apiPath + '/image?src=' + encodeURIComponent(source));
        });
        fragment.querySelectorAll('a[href]').forEach((link) => {
            const href = link.getAttribute('href');
            if (/^https?:/i.test(href)) {
                link.setAttribute('target', '_blank');
                link.setAttribute('rel', 'noopener noreferrer');
            }
        });
    }

    async function renderDiagrams(currentGeneration) {
        const diagrams = Array.from(preview.querySelectorAll('.diagram'));
        for (let index = 0; index < diagrams.length; index += 1) {
            const diagram = diagrams[index];
            const source = diagram.querySelector('.diagram__source');
            if (!source) {
                continue;
            }
            const text = source.textContent;
            try {
                const parsed = await mermaid.parse(text, { suppressErrors: true });
                if (!parsed) {
                    throw new Error('Mermaid 语法不正确');
                }
                const result = await mermaid.render('mermaid-' + currentGeneration + '-' + index, text);
                if (currentGeneration !== generation || !diagram.isConnected) {
                    return;
                }
                diagram.innerHTML = result.svg;
            } catch (error) {
                if (currentGeneration !== generation || !diagram.isConnected) {
                    return;
                }
                const notice = document.createElement('div');
                notice.className = 'diagram__error';
                notice.textContent = 'Mermaid 图表无法渲染，请检查语法。';
                diagram.insertBefore(notice, source);
                console.error('Mermaid 图表渲染失败', error);
            }
        }
    }

    async function loadPreview() {
        try {
            const response = await fetch(apiPath + '/document?version=' + encodeURIComponent(renderedVersion), {
                cache: 'no-store',
            });
            const data = await response.json();
            if (!response.ok) {
                throw new Error(data.error || '无法获取文档内容。');
            }
            filename.textContent = data.name;
            document.title = data.name + ' · Markdown Focus Preview';
            if (!Object.prototype.hasOwnProperty.call(data, 'content')) {
                status.textContent = '内容已是最新';
                status.classList.remove('sidebar__status--error');
                return;
            }

            const oldScrollY = window.scrollY;
            const html = marked.parse(data.content);
            const fragment = DOMPurify.sanitize(html, {
                RETURN_DOM_FRAGMENT: true,
                FORBID_TAGS: ['script', 'style', 'iframe', 'object', 'embed', 'form'],
                FORBID_ATTR: ['style'],
            });
            prepareImages(fragment);
            preview.replaceChildren(fragment);
            renderedVersion = data.version;
            generation += 1;
            status.textContent = data.content ? '预览已更新' : '文档为空';
            status.classList.remove('sidebar__status--error');
            window.scrollTo(0, oldScrollY);
            await renderDiagrams(generation);
        } catch (error) {
            status.textContent = error.message || '无法连接预览服务。';
            status.classList.add('sidebar__status--error');
            console.error('Markdown 预览更新失败', error);
        }
    }

    async function refreshPreview() {
        if (refreshInProgress) {
            refreshPending = true;
            return;
        }
        refreshInProgress = true;
        try {
            do {
                refreshPending = false;
                await loadPreview();
            } while (refreshPending);
        } finally {
            refreshInProgress = false;
        }
    }

    window.addEventListener('focus', refreshPreview);
    document.addEventListener('visibilitychange', () => {
        if (document.visibilityState === 'visible') {
            refreshPreview();
        }
    });
    window.addEventListener('pageshow', refreshPreview);
    refreshPreview();
})();
