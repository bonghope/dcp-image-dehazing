'use strict';

const form = document.querySelector('form');
const input = form.elements.image;
const results = document.getElementById('results');
const status = document.getElementById('processing-status');
const buttons = form.querySelectorAll('button');
const parameterNames = ['size', 'strength', 'floor'];
let lastUploadedImage = null;
let analysis = null;

input.addEventListener('change', async () => {
    analysis?.abort();
    analysis = null;
    const file = input.files[0];
    if (!file) {
        for (const button of buttons) button.disabled = false;
        status.hidden = true;
        return;
    }

    const controller = new AbortController();
    analysis = controller;
    const data = new FormData();
    data.set('image', file);
    for (const button of buttons) button.disabled = true;
    status.hidden = false;
    status.textContent = 'Đang phân tích ảnh để gợi ý thông số…';

    try {
        const response = await fetch(form.dataset.suggestUrl, {
            method: 'POST', body: data, signal: controller.signal
        });
        const result = await response.json();
        if (analysis !== controller) return;
        if (!response.ok) {
            status.textContent = result.error ?? 'Không thể phân tích ảnh.';
            return;
        }
        for (const name of parameterNames) form.elements[name].value = result.params[name];
        status.textContent = 'Đã điền thông số gợi ý dựa trên ' + result.notes.join(', ')
            + '. Bạn có thể chỉnh lại trước khi bấm Xử lý ảnh.';
    } catch {
        if (analysis === controller) {
            status.textContent = 'Không tải được gợi ý. Bạn vẫn có thể đặt thông số bằng tay.';
        }
    } finally {
        if (analysis === controller) {
            analysis = null;
            for (const button of buttons) button.disabled = false;
        }
    }
});

form.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (analysis || input.disabled) return;
    const action = event.submitter?.value ?? 'upload';
    const selectedImage = input.files[0] ?? lastUploadedImage;
    const data = new FormData(form);
    data.set('action', action);
    data.delete('image');
    if (action === 'upload' && selectedImage) {
        data.set('image', selectedImage);
    }

    input.disabled = true;
    for (const button of buttons) button.disabled = true;
    status.hidden = false;
    status.textContent = 'Đang xử lý ảnh…';
    results.setAttribute('aria-busy', 'true');

    try {
        const response = await fetch(window.location.href, { method: 'POST', body: data });
        const page = new DOMParser().parseFromString(await response.text(), 'text/html');
        const nextResults = page.getElementById('results');
        if (!nextResults) throw new Error('Missing results');

        if (response.ok) {
            results.replaceChildren(...nextResults.childNodes);
            if (action === 'upload') lastUploadedImage = selectedImage;
            status.textContent = action === 'sample'
                ? 'Đã xử lý ảnh mẫu.'
                : 'Đã xử lý ' + selectedImage.name + '. Bạn có thể đổi thông số rồi xử lý lại.';
        } else {
            status.textContent = nextResults.querySelector('[role="alert"]')?.textContent
                ?? 'Không thể xử lý ảnh. Hãy thử lại.';
        }
    } catch {
        status.textContent = 'Không nhận được kết quả. Hãy kiểm tra backend và thử lại.';
    } finally {
        results.removeAttribute('aria-busy');
        input.disabled = false;
        for (const button of buttons) button.disabled = false;
    }
});

results.addEventListener('input', (event) => {
    const slider = event.target;
    if (slider.matches('.comparison-range')) {
        slider.closest('.comparison-stage').style.setProperty('--split', slider.value + '%');
    }
});
