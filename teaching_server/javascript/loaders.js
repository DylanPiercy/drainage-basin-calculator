async function loadTabContent(tabId, file) {
    const container = document.getElementById(tabId);
    if (container && !container.dataset.loaded) {
        try {
            const response = await fetch(file);
            container.innerHTML = await response.text();
            container.dataset.loaded = "true";
        } catch (e) {
            container.innerHTML = "<p><i>Failed to load content.</i></p>";
        }
    }
}

async function loadMapsSubtabContent(subtabId, file) {
    const container = document.getElementById(subtabId);
    if (container && !container.dataset.loaded) {
        try {
            const response = await fetch(file);
            container.innerHTML = await response.text();
            container.dataset.loaded = "true";
        } catch (e) {
            container.innerHTML = "<p><i>Failed to load map links.</i></p>";
        }
    }
}

async function loadStatsSubtabContent(subtabId, file) {
    const container = document.getElementById(subtabId);
    if (container && !container.dataset.loaded) {
        try {
            const response = await fetch(file);
            container.innerHTML = await response.text();
            container.dataset.loaded = "true";
        } catch (e) {
            container.innerHTML = "<p><i>Failed to load statistics.</i></p>";
        }
    }
}

document.addEventListener('DOMContentLoaded', function() {
    loadTabContent('home', 'tabs/home_tab.html');
    loadMapsSubtabContent('maps-d8', 'tabs/maps_d8_tab.html');
    loadMapsSubtabContent('maps-dinf', 'tabs/maps_dinf_tab.html');
    loadStatsSubtabContent('stats-d8', 'tabs/stats_d8_tab.html');
    loadStatsSubtabContent('stats-dinf', 'tabs/stats_dinf_tab.html');
});
