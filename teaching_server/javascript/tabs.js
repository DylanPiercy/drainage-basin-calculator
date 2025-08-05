function showTab(tabId) {
    document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    document.getElementById(tabId).classList.add('active');
    document.querySelector('.tab-btn[onclick*="' + tabId + '"]').classList.add('active');
}

function showMapsSubtab(subtab) {
    document.querySelectorAll('.maps-subtab-content').forEach(s => s.classList.remove('active'));
    document.querySelectorAll('.maps-subtab-btn').forEach(b => b.classList.remove('active'));
    document.getElementById('maps-' + subtab).classList.add('active');
    document.querySelector('.maps-subtab-btn[onclick*="' + subtab + '"]').classList.add('active');
}

function showStatsSubtab(subtab) {
    document.querySelectorAll('.stats-subtab-content').forEach(s => s.classList.remove('active'));
    document.querySelectorAll('.stats-subtab-btn').forEach(b => b.classList.remove('active'));
    document.getElementById('stats-' + subtab).classList.add('active');
    document.querySelector('.stats-subtab-btn[onclick*="' + subtab + '"]').classList.add('active');
}
