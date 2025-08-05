function downloadMap(href) {
    const link = document.createElement('a');
    link.href = href;
    link.download = href.split('/').pop();
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
}
