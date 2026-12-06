const livePanel = document.createElement('section');
livePanel.className = 'panel';
livePanel.hidden = true;
document.querySelector('footer').before(livePanel);

const liveButton = document.createElement('button');
liveButton.textContent = 'CANLI İY GOL';
document.querySelector('.tabs').append(liveButton);

let liveMode = false;
let loading = false;
let lastUpdate = null;

function toggleLive(on) {
    liveMode = on;
    livePanel.hidden = !on;
    document.getElementById('results').hidden = on;
    liveButton.classList.toggle('active', on);

    if (on) {
        document.querySelectorAll('.tabs button:not(:last-child)')
            .forEach(b => b.classList.remove('active'));
        refreshLive();
    }
}

liveButton.onclick = () => toggleLive(true);

document.querySelectorAll('.tabs button:not(:last-child)')
    .forEach(b => b.addEventListener('click', () => toggleLive(false)));

async function refreshLive(manual = false) {
    if (!liveMode || loading) return;

    loading = true;

    const oldButton = livePanel.querySelector('button');

    if (oldButton) {
        oldButton.disabled = true;
        oldButton.textContent = 'Kontrol ediliyor...';
    }

    try {
        const r = await fetch(
            'live.json?ts=' + Date.now(),
            {cache: 'no-store'}
        );

        if (!r.ok) throw Error('HTTP ' + r.status);

        const d = await r.json();
        const age = Math.max(0, (Date.now() - Date.parse(d.updated_at)) / 60000);
        const fresh = Number.isFinite(age) && age <= 7;
        const changed = lastUpdate !== d.updated_at;

        lastUpdate = d.updated_at;

        livePanel.innerHTML = `
            <h2>Canlı ilk yarı analizi</h2>
            <p>Başarılı: ${Number(d.success || 0)}
            · Başarısız: ${Number(d.failure || 0)}</p>
            <p>Son veri: ${escapeHTML(new Date(d.updated_at).toLocaleString('tr-TR'))}</p>
            <p>Veri yaşı: ${Math.floor(age)} dakika</p>
            <p>Son kontrol: ${new Date().toLocaleTimeString('tr-TR')}</p>
            <p style="color:${fresh ? '#22c55e' : '#f59e0b'}">
                ${fresh ? '● Veri güncel' : '● Veri gecikmiş'}
            </p>
        `;

        const reload = document.createElement('button');
        reload.textContent = '🔄 Yenile';
        reload.onclick = () => refreshLive(true);
        livePanel.append(reload);

        if (manual) {
            const msg = document.createElement('p');
            msg.textContent = changed
                ? 'Yeni veri alındı.'
                : 'Kontrol tamamlandı. Sunucuda henüz yeni veri yok.';
            livePanel.append(msg);
        }

        if (!fresh) {
            const warning = document.createElement('p');
            warning.textContent =
                'Yeni sunucu verisi bekleniyor. Eski verilerle seçim yapılmaz.';
            livePanel.append(warning);
            return;
        }

        for (const m of d.matches || []) {
            const el = document.createElement('article');
            el.className = 'panel';

            const status = m.minute < 25
                ? 'Analiz zamanı bekleniyor (25. dk)'
                : m.score == null
                ? 'Yetersiz istatistik'
                : m.selection
                ? 'Gol adayı (deneysel)'
                : 'Takip / seçim yok';

            el.innerHTML = `
                <strong>${escapeHTML(m.home)} – ${escapeHTML(m.away)}</strong>
                <p>${escapeHTML(m.league)} · ${Number(m.minute)}. dk · 0-0</p>
                <p>Toplam şut: ${escapeHTML(m.current?.stats?.shots ?? 'Veri yok')}</p>
                <p>İsabetli şut: ${escapeHTML(m.current?.stats?.target ?? 'Veri yok')}</p>
                <p>Korner: ${escapeHTML(m.current?.stats?.corners ?? 'Veri yok')}</p>
                <p>Ceza sahası içi şut: ${escapeHTML(m.current?.stats?.inside ?? 'Veri yok')}</p>
                <p>xG: ${escapeHTML(m.current?.stats?.xg ?? 'Veri yok')}</p>
                <p>Model puanı: ${escapeHTML(m.score ?? 'Henüz hesaplanmadı')} / 100</p>
                <p><strong>${escapeHTML(status)}</strong></p>
            `;

            livePanel.append(el);
        }

        if (!d.matches?.length) {
            livePanel.append('Uygun canlı maç yok.');
        }

    } catch (e) {
        livePanel.textContent = 'Veri alınamadı: ' + e.message;

        const retry = document.createElement('button');
        retry.textContent = 'Tekrar dene';
        retry.onclick = () => refreshLive(true);
        livePanel.append(retry);

    } finally {
        loading = false;
    }
}

setInterval(() => refreshLive(), 30000);

document.addEventListener('visibilitychange', () => {
    if (!document.hidden) refreshLive();
});
