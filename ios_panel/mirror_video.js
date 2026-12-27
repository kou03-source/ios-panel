// SPDX-License-Identifier: GPL-3.0-or-later
// Inserted before pymobiledevice3's viewer starts its video stream.
const videoPage = new URL(location.href);
const compatibleVideo = videoPage.searchParams.get('video') !== 'hevc';
const videoStreamUrl = compatibleVideo ? '/stream.bin?ios-panel-video=jpeg' : '/stream.bin';
const videoModeButton = document.createElement('button');
videoModeButton.type = 'button';
videoModeButton.className = 'btn';
videoModeButton.textContent = compatibleVideo ? '映像: 互換モード' : '映像: HEVC';
videoModeButton.title = compatibleVideo ? 'クリックしてブラウザのHEVCデコードに切り替え' : 'クリックして互換モードに切り替え';
videoModeButton.addEventListener('click', () => {
    if (compatibleVideo) videoPage.searchParams.set('video', 'hevc');
    else videoPage.searchParams.delete('video');
    location.assign(videoPage);
});
fpsEl.after(videoModeButton);

const controlCenterButton = document.createElement('button');
controlCenterButton.type = 'button';
controlCenterButton.className = 'btn';
controlCenterButton.textContent = '消音モードを開く';
controlCenterButton.title = 'iPhoneのコントロールセンターを開く';
const silentModeStatus = document.createElement('div');
silentModeStatus.setAttribute('role', 'status');
document.getElementById('screenshot').after(controlCenterButton, silentModeStatus);

controlCenterButton.addEventListener('click', async () => {
    if (!lastFrame || deviceDisconnected || !offlineOverlay.classList.contains('hidden')) {
        silentModeStatus.textContent = 'iPhoneの画面が表示されてから押してください。';
        return;
    }
    if (canvas.width > canvas.height) {
        silentModeStatus.textContent = 'iPhoneを縦向きにしてから押してください。';
        return;
    }

    const rect = canvas.getBoundingClientRect();
    const at = (offset) => touchCoords({clientX: rect.right - rect.width * 0.08, clientY: rect.top + rect.height * offset});
    const send = async (type, point) => {
        const response = await fetch('/touch', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({type, ...point}),
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
    };

    releaseActive();
    controlCenterButton.disabled = true;
    let point = at(0.008);
    try {
        try {
            await send('contact', point);
            for (let step = 1; step <= 10; step++) {
                await new Promise(resolve => setTimeout(resolve, 20));
                point = at(0.008 + step * 0.048);
                await send('contact', point);
            }
        } finally {
            await send('release', point);
        }
        silentModeStatus.textContent = 'iPhone画面のベルのアイコンをクリックして、消音モードをオン／オフにします。';
    } catch (_) {
        silentModeStatus.textContent = '操作を送れませんでした。画面操作の接続を確認してください。';
    } finally {
        controlCenterButton.disabled = false;
    }
});

class JpegVideoDecoder {
    static async isConfigSupported() {
        return {supported: typeof createImageBitmap === 'function'};
    }

    constructor({output, error}) {
        this.output = output;
        this.error = error;
        this.state = 'unconfigured';
        this.pending = null;
        this.busy = false;
    }

    configure() {
        this.state = 'configured';
    }

    close() {
        this.state = 'closed';
        this.pending = null;
    }

    decode({data}) {
        this.pending = data;
        if (!this.busy) this.decodePending();
    }

    async decodePending() {
        this.busy = true;
        try {
            while (this.pending && this.state === 'configured') {
                const data = this.pending;
                this.pending = null;
                const bitmap = await createImageBitmap(new Blob([data], {type: 'image/jpeg'}));
                if (this.state === 'closed') {
                    bitmap.close();
                    break;
                }
                // The shared drawing and rotation code expects VideoFrame dimensions.
                bitmap.displayWidth = bitmap.width;
                bitmap.displayHeight = bitmap.height;
                this.output(bitmap);
            }
        } catch (error) {
            if (this.state !== 'closed') {
                this.close();
                this.error(error);
            }
        } finally {
            this.busy = false;
        }
    }
}

const videoBackend = compatibleVideo
    ? {VideoDecoder: JpegVideoDecoder, StreamChunk: function (chunk) { return chunk; }}
    : {VideoDecoder: window.VideoDecoder, StreamChunk: window.EncodedVideoChunk};
