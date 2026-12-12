let performanceChart = null;
let breakdownChart = null;

// Fetch metrics and update dashboard
async function updateMetrics() {
    try {
        const response = await fetch('/api/metrics');
        const data = await response.json();

        // Update metric cards
        document.getElementById('total-requests').textContent = data.total_requests;
        document.getElementById('hit-rate').textContent = data.hit_rate + '%';
        document.getElementById('cache-hits').textContent = data.cache_hits;
        document.getElementById('cached-prompts').textContent = data.cached_prompts;
        document.getElementById('tokens-saved').textContent = data.total_tokens_saved.toLocaleString();
        document.getElementById('cost-saved').textContent = '$' + data.total_cost_saved.toFixed(2);

        // Update charts
        updateCharts(data);
    } catch (error) {
        console.error('Error fetching metrics:', error);
    }
}

function updateCharts(data) {
    // Performance chart
    const performanceCtx = document.getElementById('performanceChart').getContext('2d');

    if (performanceChart) {
        performanceChart.data.labels = ['Cache Hits', 'Cache Misses'];
        performanceChart.data.datasets[0].data = [data.cache_hits, data.cache_misses];
        performanceChart.update();
    } else {
        performanceChart = new Chart(performanceCtx, {
            type: 'doughnut',
            data: {
                labels: ['Cache Hits', 'Cache Misses'],
                datasets: [{
                    data: [data.cache_hits, data.cache_misses],
                    backgroundColor: ['#667eea', '#ff6b6b'],
                    borderColor: '#fff',
                    borderWidth: 2
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: true,
                plugins: {
                    legend: {
                        position: 'bottom'
                    }
                }
            }
        });
    }

    // Breakdown chart
    const breakdownCtx = document.getElementById('breakdownChart').getContext('2d');

    if (breakdownChart) {
        breakdownChart.data.datasets[0].data = [
            data.total_tokens_saved,
            data.total_cost_saved
        ];
        breakdownChart.update();
    } else {
        breakdownChart = new Chart(breakdownCtx, {
            type: 'bar',
            data: {
                labels: ['Tokens Saved', 'Cost Saved ($)'],
                datasets: [{
                    label: 'Savings',
                    data: [data.total_tokens_saved / 1000, data.total_cost_saved * 1000], // Scale for visibility
                    backgroundColor: ['#667eea', '#764ba2'],
                    borderRadius: 5,
                    borderColor: '#fff',
                    borderWidth: 2
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: true,
                indexAxis: 'y',
                plugins: {
                    legend: {
                        display: false
                    }
                }
            }
        });
    }
}

// Update metrics every 2 seconds
setInterval(updateMetrics, 2000);

// Initial load
updateMetrics();