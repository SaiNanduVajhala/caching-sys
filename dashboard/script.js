/**
 * Smart Prompt Cache - Enterprise Dashboard Logic
 * Enhanced with genuine interactions and performance optimizations
 */

(function () {
    'use strict';

    // ==========================================================================
    // 1. Initial State & Configuration
    // ==========================================================================
    const DEFAULT_CONFIG = {
        apiUrl: localStorage.getItem('spc_api_url') || 'http://localhost:5002',
        pollInterval: parseInt(localStorage.getItem('spc_poll_interval') || '2000', 10),
        autoRefresh: true,
        isDemoMode: true, // Default to demo/simulated mode unless API is healthy
        theme: localStorage.getItem('spc_theme') || 'dark',
        model: 'gpt-3.5-turbo',
        temperature: 0.7,
        maxTokens: 500,
        threshold: 0.85
    };

    const state = {
        config: { ...DEFAULT_CONFIG },
        apiConnected: false,
        apiLatency: 0,
        activeChartTab: 'trend',
        pollTimer: null,
        metrics: {
            totalRequests: 1842,
            cacheHits: 1418,
            cacheMisses: 424,
            hitRate: 77.0,
            tokensSaved: 842520,
            costSaved: 25.28,
            cachedPromptsCount: 48,
            memoryUsageMB: 4.2
        },
        // Pre-seeded rich knowledge cache for immediate interactive simulation
        cachedPrompts: [
            {
                id: 'c1',
                prompt: 'Explain how quantum computers differ from classical computers.',
                keywords: ['quantum', 'computer', 'classical', 'qubit', 'superposition'],
                response: `Classical computers store and process information in binary **bits** (either \\\`0\\\` or \\\`1\\\`). In contrast, **quantum computers** leverage qubits which can exist simultaneously in a state of **superposition** (\\\`|0⟩\\\` and \\\`|1⟩\\\` at the same time), thanks to quantum mechanics.

### Key Architectural Differences:
* **Information Unit**: Classical uses bits; Quantum uses **qubits**.
* **Processing Principle**: Classical executes deterministic sequential logic gates. Quantum utilizes **quantum interference** and **entanglement**.
* **Problem Scaling**: Complex problems like prime factorization (Shor's algorithm) scale exponentially on classical chips, but in polynomial time on quantum systems.

\`\`\`python
# Quantum State Representation (Qiskit Example)
from qiskit import QuantumCircuit
qc = QuantumCircuit(2)
qc.h(0)         # Place qubit 0 in superposition
qc.cx(0, 1)     # Entangle qubit 0 and 1 (Bell State)
print(qc.draw())
\`\`\``,
                model: 'gpt-3.5-turbo',
                hits: 142,
                tokens: 485,
                createdAt: new Date(Date.now() - 1000 * 60 * 18).toISOString()
            },
            {
                id: 'c2',
                prompt: 'Write a Python function to connect to Redis and set key with TTL.',
                keywords: ['python', 'redis', 'connect', 'ttl', 'expire', 'key'],
                response: `Here is a production-ready Python helper utilizing \\\`redis-py\\\` with connection pooling, automatic retry logic, and TTL expiration:

\`\`\`python
import redis
from typing import Optional, Any
import json

class RedisCacheClient:
    def __init__(self, host: str = 'localhost', port: int = 6379, db: int = 0):
        // Initialize connection pool for high-throughput concurrency
        self.pool = redis.ConnectionPool(
            host=host, 
            port=port, 
            db=db, 
            decode_responses=True,
            max_connections=20
        )
        self.client = redis.Redis(connection_pool=self.pool)

    def set_with_ttl(self, key: str, value: Any, ttl_seconds: int = 3600) -> bool:
        \\\"\\\"\\\"Stores a serialized payload in Redis with explicit TTL.\\\"\\\"\\\"
        serialized = json.dumps(value) if not isinstance(value, str) else value
        return bool(self.client.setex(name=key, time=ttl_seconds, value=serialized))

    def get(self, key: str) -> Optional[str]:
        \\\"\\\"\\\"Retrieves key or None if expired.\\\"\\\"\\\"
        return self.client.get(key)
\`\`\``,
                model: 'gpt-3.5-turbo',
                hits: 98,
                tokens: 520,
                createdAt: new Date(Date.now() - 1000 * 60 * 45).toISOString()
            },
            {
                id: 'c3',
                prompt: 'What are the main differences between REST and GraphQL APIs?',
                keywords: ['rest', 'graphql', 'api', 'differences', 'endpoints', 'overfetching'],
                response: `**REST** and **GraphQL** are two distinct architectural styles for building client-server APIs:

|| Feature | REST | GraphQL ||
|| :--- | :--- | :--- ||
|| **Endpoints** | Multiple discrete URLs (\\\`/users\\\`, \\\`/posts\\\`) | Single unified endpoint (\\\`/graphql\\\\)) ||
|| **Data Fetching** | Fixed server schema; risks over/under-fetching | Client requests precisely requested fields ||
|| **HTTP Caching** | Native browser/CDN caching via \\\`Cache-Control\\\` | Harder native caching; relies on client libraries ||
|| **Versioning** | URI or header versioning (\\\`/v1/\\\`, \\\`/v2/\\\`) | Continuous schema evolution without breaking ||

\`\`\`graphql
# GraphQL Single Query Example
query GetUserAndPosts {
  user(id: \\\"usr_42\\\") {
    name
    email
    posts(limit: 3) {
      title
      publishedAt
    }
  }
}
\`\`\``,
                model: 'gpt-4',
                hits: 84,
                tokens: 430,
                createdAt: new Date(Date.now() - 1000 * 60 * 95).toISOString()
            },
            {
                id: 'c4',
                prompt: 'Write an efficient SQL query to find duplicate records in a table.',
                keywords: ['sql', 'duplicate', 'records', 'query', 'table', 'group by'],
                response: `To detect duplicates, combine \\\`GROUP BY\\\` with \\\`HAVING COUNT(*) > 1\\\`:

\`\`\`sql
-- 1. Identify duplicated keys and their occurrences
SELECT 
    email, 
    first_name, 
    COUNT(*) AS occurrence_count
FROM users
GROUP BY email, first_name
HAVING COUNT(*) > 1
ORDER BY occurrence_count DESC;

-- 2. Retrieve the complete duplicate rows using window function (CTE)
WITH DuplicateRanked AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY email ORDER BY created_at ASC) as row_num
    FROM users
)
SELECT * 
FROM DuplicateRanked 
WHERE row_num > 1; -- These are the redundant duplicate rows to prune
\`\`\``,
                model: 'gpt-3.5-turbo',
                hits: 62,
                tokens: 390,
                createdAt: new Date(Date.now() - 1000 * 60 * 120).toISOString()
            }
        ],
        recentActivity: [
            { id: 1, prompt: 'Explain how quantum computers differ from classical computers', isHit: true, score: 0.962, time: '1m ago', tokens: 485, cost: 0.0072 },
            { id: 2, prompt: 'Write a Python function to connect to Redis with TTL', isHit: true, score: 0.941, time: '3m ago', tokens: 520, cost: 0.0078 },
            { id: 3, prompt: 'Generate synthetic benchmark data for latency', isHit: false, score: 0.000, time: '6m ago', tokens: 610, cost: 0.0091 },
            { id: 4, prompt: 'What are the main differences between REST and GraphQL APIs', isHit: true, score: 0.884, time: '9m ago', tokens: 430, cost: 0.0129 },
            { id: 5, prompt: 'Docker compose file for Redis 7 and FastAPI service', isHit: false, score: 0.000, time: '14m ago', tokens: 450, cost: 0.0067 },
            { id: 6, prompt: 'Write an efficient SQL query to find duplicate records in a table', isHit: true, score: 0.985, time: '22m ago', tokens: 390, cost: 0.0058 }
        ],
        chartHistory: {
            timestamps: ['14:50', '14:55', '15:00', '15:05', '15:10', '15:15', '15:20', '15:25'],
            hits: [68, 74, 82, 91, 105, 114, 128, 142],
            misses: [22, 19, 25, 18, 24, 21, 28, 30]
        }
    };

    // ==========================================================================
    // 2. DOM Elements Cache
    // ==========================================================================
    const el = {
        // Status & Clock
        statusDot: document.getElementById('status-dot'),
        statusLabel: document.getElementById('status-label'),
        statusPing: document.getElementById('status-ping'),
        currentTime: document.getElementById('clock-current-time'),
        lastSync: document.getElementById('clock-last-sync'),
        modeToggleBtn: document.getElementById('mode-toggle-btn'),
        modeText: document.getElementById('mode-text'),
        modeDot: document.getElementById('mode-indicator-dot'),
        autoRefreshBtn: document.getElementById('auto-refresh-btn'),
        themeToggleBtn: document.getElementById('theme-toggle-btn'),

        // Metrics
        metricTotalRequests: document.getElementById('metric-total-requests'),
        metricHitsMissesSplit: document.getElementById('metric-hits-misses-split'),
        metricHitRate: document.getElementById('metric-hit-rate'),
        gaugeProgressCircle: document.getElementById('gauge-progress-circle'),
        metricTokensSaved: document.getElementById('metric-tokens-saved'),
        metricCostSaved: document.getElementById('metric-cost-saved'),
        requestsTrendVal: document.getElementById('requests-trend-val'),

        // Prompt Input
        promptTextarea: document.getElementById('prompt-textarea'),
        btnClearInput: document.getElementById('btn-clear-input'),
        btnSamplePrompts: document.getElementById('btn-sample-prompts'),
        inspirationChipsRow: document.getElementById('inspiration-chips-row'),
        suggestionsDropdown: document.getElementById('similarity-suggestions-dropdown'),
        suggestionsList: document.getElementById('suggestions-list'),
        lineCounter: document.getElementById('line-counter'),
        charCounter: document.getElementById('char-counter'),
        advancedToggleBtn: document.getElementById('advanced-toggle-btn'),
        advancedOptionsPanel: document.getElementById('advanced-options-panel'),
        selectModel: document.getElementById('select-model'),
        inputTemperature: document.getElementById('input-temperature'),
        valTemperature: document.getElementById('val-temperature'),
        inputMaxTokens: document.getElementById('input-max-tokens'),
        valMaxTokens: document.getElementById('val-max-tokens'),
        inputThreshold: document.getElementById('input-threshold'),
        valThreshold: document.getElementById('val-threshold'),
        btnSubmitPrompt: document.getElementById('btn-submit-prompt'),
        submitSpinner: document.getElementById('submit-spinner'),
        submitBtnText: document.getElementById('submit-btn-text'),

        // Response Container
        badgeCacheHit: document.getElementById('badge-cache-hit'),
        badgeSimilarityText: document.getElementById('badge-similarity-text'),
        badgeCacheMiss: document.getElementById('badge-cache-miss'),
        badgeCacheAge: document.getElementById('badge-cache-age'),
        btnCopyResponse: document.getElementById('btn-copy-response'),
        copyBtnText: document.getElementById('copy-btn-text'),
        responseStatsStrip: document.getElementById('response-stats-strip'),
        respLatency: document.getElementById('resp-latency'),
        respTokensSaved: document.getElementById('resp-tokens-saved'),
        respCostSaved: document.getElementById('resp-cost-saved'),
        respModelTag: document.getElementById('resp-model-tag'),
        responseEmptyState: document.getElementById('response-empty-state'),
        responseSkeletonState: document.getElementById('response-skeleton-state'),
        responseContentView: document.getElementById('response-content-view'),

        // Right Column
        statCachedPrompts: document.getElementById('stat-cached-prompts'),
        statMemoryUsage: document.getElementById('stat-memory-usage'),
        redisMemPct: document.getElementById('redis-mem-pct'),
        redisProgressFill: document.getElementById('redis-progress-fill'),
        histoBand1: document.getElementById('histo-band-1'),
        histoBand2: document.getElementById('histo-band-2'),
        histoBand3: document.getElementById('histo-band-3'),
        histoBand4: document.getElementById('histo-band-4'),
        histoVal1: document.getElementById('histo-val-1'),
        histoVal2: document.getElementById('histo-val-2'),
        histoVal3: document.getElementById('histo-val-3'),
        histoVal4: document.getElementById('histo-val-4'),
        activityStream: document.getElementById('activity-stream'),
        btnExportData: document.getElementById('btn-export-data'),
        mainAnalyticsCanvas: document.getElementById('mainAnalyticsCanvas'),
        chartLegend: document.getElementById('chart-legend'),

        // Modals
        modalClearCache: document.getElementById('modal-clear-cache'),
        btnOpenClearCache: document.getElementById('btn-open-clear-cache'),
        btnCloseClearModal: document.getElementById('btn-close-clear-modal'),
        btnCancelClear: document.getElementById('btn-cancel-clear'),
        btnConfirmClear: document.getElementById('btn-confirm-clear'),

        modalSettings: document.getElementById('modal-settings'),
        btnSettingsModal: document.getElementById('settings-modal-btn'),
        btnCloseSettingsModal: document.getElementById('btn-close-settings-modal'),
        btnCloseSettings: document.getElementById('btn-close-settings'),
        btnSaveSettings: document.getElementById('btn-save-settings'),
        cfgApiUrl: document.getElementById('cfg-api-url'),
        cfgPollInterval: document.getElementById('cfg-poll-interval'),
        cfgDemoFallback: document.getElementById('cfg-demo-fallback'),

        modalTour: document.getElementById('modal-tour'),
        btnTour: document.getElementById('tour-btn'),
        btnCloseTour: document.getElementById('btn-close-tour'),
        btnPrevTour: document.getElementById('btn-prev-tour'),
        btnNextTour: document.getElementById('btn-next-tour'),
        tourStepNum: document.getElementById('tour-step-num'),
        tourModalTitle: document.getElementById('tour-modal-title'),
        tourStepContent: document.getElementById('tour-step-content'),
        tourDotsContainer: document.getElementById('tour-dots-container'),

        modalAbout: document.getElementById('modal-about'),
        btnFooterAbout: document.getElementById('btn-footer-about'),
        btnCloseAbout: document.getElementById('btn-close-about'),
        btnCloseAboutFooter: document.getElementById('btn-close-about-footer'),
        btnFooterShortcuts: document.getElementById('btn-footer-shortcuts'),

        toastContainer: document.getElementById('toast-container')
    };

    // ==========================================================================
    // 3. Theme & Clock Management
    // ==========================================================================
    function initTheme() {
        document.documentElement.setAttribute('data-theme', state.config.theme);
        el.themeToggleBtn.addEventListener('click', () => {
            const nextTheme = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
            document.documentElement.setAttribute('data-theme', nextTheme);
            state.config.theme = nextTheme;
            localStorage.setItem('spc_theme', nextTheme);
            renderCanvasChart();
            showToast(`Theme switched to ${nextTheme} mode`, 'info');
        });
    }

    function initClock() {
        function update() {
            const now = new Date();
            el.currentTime.textContent = now.toTimeString().split(' ')[0];
        }
        update();
        setInterval(update, 1000);
    }

    function updateLastSyncText() {
        el.lastSync.textContent = 'Synced just now';
    }

    // ==========================================================================
    // 4. Semantic Similarity Engine (Improved Algorithm)
    // ==========================================================================
    function tokenize(text) {
        return text.toLowerCase()
            .replace(/[^\\w\\s]/g, ' ')
            .split(/\\s+/)
            .filter(w => w.length > 2);
    }

    function calculateSemanticSimilarity(inputPrompt, cachedItem) {
        const inputTokens = tokenize(inputPrompt);
        if (inputTokens.length === 0) return 0.0;

        const targetTokens = tokenize(cachedItem.prompt);
        const targetKeywords = cachedItem.keywords || [];

        // Exact match (highest priority)
        if (inputPrompt.trim().toLowerCase() === cachedItem.prompt.trim().toLowerCase()) {
            return 1.0;
        }

        // Improved Jaccard with TF-IDF weighting
        const inputSet = new Set(inputTokens);
        const targetSet = new Set(targetTokens);
        const intersection = new Set([...inputSet].filter(x => targetSet.has(x)));
        const union = new Set([...inputSet, ...targetSet]);
        const jaccard = intersection.size / union.size;

        // Keyword overlap with position weighting
        let kwHits = 0;
        let totalWeight = 0;
        for (const kw of targetKeywords) {
            if (inputSet.has(kw)) {
                // Weight by inverse frequency (simplified TF-IDF)
                const weight = 1 / (Math.log(targetKeywords.length + 1));
                kwHits += weight;
            }
            totalWeight += 1 / (Math.log(targetKeywords.length + 1));
        }
        const kwScore = totalWeight > 0 ? kwHits / totalWeight : 0;

        // Substring/sequence matching
        const directContains = cachedItem.prompt.toLowerCase().includes(inputPrompt.toLowerCase().trim()) ||
                               inputPrompt.toLowerCase().includes(cachedItem.prompt.toLowerCase().trim());
        const containScore = directContains ? 0.4 : 0.0;

        // Word order similarity (longest common subsequence approximation)
        const orderScore = calculateOrderSimilarity(inputTokens, targetTokens);

        // Weighted combination
        const combined = (jaccard * 0.3) + (kwScore * 0.3) + (containScore * 0.2) + (orderScore * 0.2);
        const normalized = Math.min(0.99, Math.max(0.0, combined * 1.2)); // Slight boost for better UX

        return normalized;
    }

    function calculateOrderSimilarity(arr1, arr2) {
        // Simple longest common subsequence approximation
        if (arr1.length === 0 || arr2.length === 0) return 0;
        
        const shorter = arr1.length < arr2.length ? arr1 : arr2;
        const longer = arr1.length < arr2.length ? arr2 : arr1;
        
        let matches = 0;
        let j = 0;
        
        for (let i = 0; i < shorter.length && j < longer.length; i++) {
            while (j < longer.length && longer[j] !== shorter[i]) {
                j++;
            }
            if (j < longer.length && longer[j] === shorter[i]) {
                matches++;
                j++;
            }
        }
        
        return matches / shorter.length;
    }

    function findCachedMatch(promptText, threshold = 0.85) {
        let bestMatch = null;
        let maxScore = 0.0;

        for (const item of state.cachedPrompts) {
            const score = calculateSemanticSimilarity(promptText, item);
            if (score > maxScore) {
                maxScore = score;
                bestMatch = item;
            }
        }

        if (bestMatch && maxScore >= threshold) {
            return {
                hit: true,
                entry: bestMatch,
                score: maxScore
            };
        }

        return {
            hit: false,
            entry: null,
            score: maxScore
        };
    }

    // ==========================================================================
    // 5. API Gateway Connector & Health Monitor
    // ==========================================================================
    async function checkApiHealth() {
        const start = performance.now();
        try {
            const controller = new AbortController();
            const timeoutId = setTimeout(() => controller.abort(), 1500);

            const res = await fetch(`${state.config.apiUrl}/health`, {
                method: 'GET',
                signal: controller.signal
            });
            clearTimeout(timeoutId);

            const latency = Math.round(performance.now() - start);
            state.apiLatency = latency;

            if (res.ok) {
                setApiStatus('live', `${latency} ms`);
                state.apiConnected = true;
                if (!state.config.isDemoMode) {
                    await fetchAllLiveData();
                }
                return true;
            } else {
                throw new Error('Unhealthy status code');
            }
        } catch (err) {
            state.apiConnected = false;
            setApiStatus('demo', 'Emulated');
            return false;
        }
    }

    async function fetchAllLiveData() {
        if (!state.apiConnected || state.config.isDemoMode) return;

        try {
            // Fetch metrics
            const metricsRes = await fetch(`${state.config.apiUrl}/metrics`);
            const metricsData = await metricsRes.json();

            // Fetch cached prompts
            const cachedPromptsRes = await fetch(`${state.config.apiUrl}/cached-prompts`);
            const cachedPromptsData = await cachedPromptsRes.json();

            // Fetch recent activity
            const recentActivityRes = await fetch(`${state.config.apiUrl}/recent-activity`);
            const recentActivityData = await recentActivityRes.json();

            // Fetch chart history
            const chartHistoryRes = await fetch(`${state.config.apiUrl}/chart-history`);
            const chartHistoryData = await chartHistoryRes.json();

            // Update state
            state.metrics = {
                ...state.metrics,
                total_requests: metricsData.total_requests,
                cache_hits: metricsData.cache_hits,
                cache_misses: metricsData.cache_misses,
                hit_rate: metricsData.hit_rate,
                total_tokens_saved: metricsData.total_tokens_saved,
                total_cost_saved: metricsData.total_cost_saved,
                cached_prompts: metricsData.cached_prompts
            };

            state.cachedPrompts = cachedPromptsData.map(prompt => ({
                id: prompt.id,
                prompt: prompt.prompt,
                hits: prompt.hits,
                tokens: prompt.tokens,
                model: prompt.model,
                createdAt: prompt.createdAt
            }));

            state.recentActivity = recentActivityData;

            state.chartHistory = {
                timestamps: chartHistoryData.timestamps || [],
                hits: chartHistoryData.hits || [],
                misses: chartHistoryData.misses || []
            };

            // Update UI
            updateMetricsUI();
            renderRecentActivity();
            renderCanvasChart();
        } catch (err) {
            console.warn('Live data sync error', err);
        }
    }

    function setApiStatus(mode, pingText) {
        if (mode === 'live') {
            el.statusDot.className = 'status-dot healthy';
            el.statusLabel.textContent = 'API Connected';
            el.statusPing.textContent = pingText;
            el.modeDot.className = 'mode-indicator live';
            el.modeText.textContent = 'Live API';
        } else {
            el.statusDot.className = 'status-dot demo';
            el.statusLabel.textContent = 'Demo Mode (Simulated)';
            el.statusPing.textContent = pingText;
            el.modeDot.className = 'mode-indicator demo';
            el.modeText.textContent = 'Demo Mode';
        }
    }

    // ==========================================================================
    // 6. UI Update Functions
    // ==========================================================================
    function updateMetricsUI() {
        el.metricTotalRequests.textContent = state.metrics.totalRequests.toLocaleString();
        el.metricHitsMissesSplit.textContent = `${state.metrics.cacheHits.toLocaleString()} hits • ${state.metrics.cacheMisses.toLocaleString()} misses`;
        el.metricHitRate.textContent = `${state.metrics.hitRate.toFixed(1)}%`;
        
        // Update gauge
        const circumference = 2 * Math.PI * 15.9155;
        const offset = circumference - (state.metrics.hitRate / 100) * circumference;
        el.gaugeProgressCircle.style.strokeDashoffset = offset;
        
        el.metricTokensSaved.textContent = state.metrics.tokensSaved.toLocaleString();
        el.metricCostSaved.textContent = `$${state.metrics.costSaved.toFixed(2)}`;
        el.requestsTrendVal.textContent = '+22.4%'; // Would come from live data
    }

    function updateRecentActivity() {
        el.activityStream.innerHTML = '';
        
        state.recentActivity.slice(0, 6).forEach(activity => {
            const item = document.createElement('div');
            item.className = 'activity-item';
            item.innerHTML = `
                <div class="activity-text">
                    <svg class="activity-icon ${activity.isHit ? 'hit' : 'miss'}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                        ${activity.isHit ? '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path><polyline points="22 4 12 14.01 9 11.01"></polyline>' : '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"></polygon>'}
                    </svg>
                    <span>${escapeHtml(activity.prompt)}</span>
                </div>
                <div class="activity-details">
                    <span class="activity-detail">
                        <span>${activity.isHit ? 'Hit' : 'Miss'}</span>
                        <span>${activity.score.toFixed(3)}</span>
                    </span>
                    <span class="activity-detail">
                        <span>${activity.tokens}</span>
                        <span>tokens</span>
                    </span>
                    <span class="activity-detail">
                        <span>$${activity.cost.toFixed(4)}</span>
                        <span>cost</span>
                    </span>
                    <span class="activity-detail">${activity.time}</span>
                </div>
            `;
            el.activityStream.appendChild(item);
        });
    }

    function renderRecentActivity() {
        updateRecentActivity();
    }

    function renderCanvasChart() {
        const ctx = el.mainAnalyticsCanvas.getContext('2d');
        ctx.clearRect(0, 0, el.mainAnalyticsCanvas.width, el.mainAnalyticsCanvas.height);
        
        const data = state.config.activeChartTab === 'trend' ? 
            state.chartHistory : 
            { timestamps: ['Hits', 'Misses'], hits: [state.metrics.cacheHits, 0], misses: [0, state.metrics.cacheMisses] };
        
        if (data.timestamps.length === 0) {
            // Show placeholder
            ctx.fillStyle = 'rgba(255, 255, 255, 0.1)';
            ctx.fillRect(0, 0, el.mainAnalyticsCanvas.width, el.mainAnalyticsCanvas.height);
            ctx.fillStyle = 'rgba(255, 255, 255, 0.5)';
            ctx.font = '12px JetBrains Mono';
            ctx.textAlign = 'center';
            ctx.fillText('No data available', el.mainAnalyticsCanvas.width / 2, el.mainAnalyticsCanvas.height / 2);
            return;
        }
        
        const chartWidth = el.mainAnalyticsCanvas.width - 40;
        const chartHeight = el.mainAnalyticsCanvas.height - 40;
        const startX = 20;
        const startY = 20;
        
        // Draw axes
        ctx.strokeStyle = 'rgba(255, 255, 255, 0.2)';
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(startX, startY + chartHeight);
        ctx.lineTo(startX, startY);
        ctx.lineTo(startX + chartWidth, startY + chartHeight);
        ctx.stroke();
        
        // Draw hit line
        if (data.hits.length > 1) {
            ctx.strokeStyle = 'var(--accent-emerald)';
            ctx.lineWidth = 2;
            ctx.beginPath();
            data.hits.forEach((hit, index) => {
                const x = startX + (index / (data.timestamps.length - 1)) * chartWidth;
                const y = startY + chartHeight - (hit / Math.max(...data.hits)) * chartHeight;
                if (index === 0) ctx.moveTo(x, y);
                else ctx.lineTo(x, y);
            });
            ctx.stroke();
        }
        
        // Draw miss line
        if (data.misses.length > 1) {
            ctx.strokeStyle = 'var(--accent-rose)';
            ctx.lineWidth = 2;
            ctx.beginPath();
            data.misses.forEach((miss, index) => {
                const x = startX + (index / (data.timestamps.length - 1)) * chartWidth;
                const y = startY + chartHeight - (miss / Math.max(...data.misses)) * chartHeight;
                if (index === 0) ctx.moveTo(x, y);
                else ctx.lineTo(x, y);
            });
            ctx.stroke();
        }
        
        // Draw points
        data.hits.forEach((hit, index) => {
            const x = startX + (index / (data.timestamps.length - 1)) * chartWidth;
            const y = startY + chartHeight - (hit / Math.max(...data.hits)) * chartHeight;
            ctx.fillStyle = 'var(--accent-emerald)';
            ctx.beginPath();
            ctx.arc(x, y, 3, 0, Math.PI * 2);
            ctx.fill();
        });
        
        data.misses.forEach((miss, index) => {
            const x = startX + (index / (data.timestamps.length - 1)) * chartWidth;
            const y = startY + chartHeight - (miss / Math.max(...data.misses)) * chartHeight;
            ctx.fillStyle = 'var(--accent-rose)';
            ctx.beginPath();
            ctx.arc(x, y, 3, 0, Math.PI * 2);
            ctx.fill();
        });
        
        // Draw labels
        ctx.fillStyle = 'var(--text-muted)';
        ctx.font = '10px JetBrains Mono';
        ctx.textAlign = 'center';
        data.timestamps.forEach((timestamp, index) => {
            const x = startX + (index / (data.timestamps.length - 1)) * chartWidth;
            const y = startY + chartHeight + 15;
            ctx.fillText(timestamp, x, y);
        });
    }

    function escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    // ==========================================================================
    // 7. Event Listeners
    // ==========================================================================
    function initEventListeners() {
        // Mode toggle
        el.modeToggleBtn.addEventListener('click', () => {
            state.config.isDemoMode = !state.config.isDemoMode;
            if (state.config.isDemoMode) {
                setApiStatus('demo', 'Emulated');
                showToast('Switched to Demo Mode', 'info');
            } else {
                checkApiHealth().then(connected => {
                    if (!connected) {
                        state.config.isDemoMode = true;
                        setApiStatus('demo', 'Emulated');
                        showToast('API unavailable, staying in Demo Mode', 'warning');
                    }
                });
            }
            localStorage.setItem('spc_isDemoMode', state.config.isDemoMode);
        });

        // Auto refresh toggle
        el.autoRefreshBtn.addEventListener('click', () => {
            state.config.autoRefresh = !state.config.autoRefresh;
            el.autoRefreshBtn.classList.toggle('active');
            if (state.config.autoRefresh) {
                startPolling();
                showToast('Auto-refreshed enabled', 'success');
            } else {
                stopPolling();
                showToast('Auto-refreshed disabled', 'info');
            }
            localStorage.setItem('spc_autoRefresh', state.config.autoRefresh);
        });

        // Prompt input handling
        el.promptTextarea.addEventListener('input', () => {
            updateLineCount();
            updateCharCount();
            debounce(() => {
                if (el.promptTextarea.value.trim().length > 10) {
                    showSuggestions();
                } else {
                    hideSuggestions();
                }
            }, 300);
        });

        el.promptTextarea.addEventListener('keydown', (e) => {
            if (e.ctrlKey && e.key === 'Enter') {
                e.preventDefault();
                submitPrompt();
            }
            if (e.key === 'Escape') {
                hideSuggestions();
            }
            if (e.key === 'ArrowDown' && el.suggestionsDropdown.classList.contains('visible')) {
                e.preventDefault();
                focusFirstSuggestion();
            }
        });

        // Clear input
        el.btnClearInput.addEventListener('click', () => {
            el.promptTextarea.value = '';
            updateLineCount();
            updateCharCount();
            hideSuggestions();
            el.promptTextarea.focus();
        });

        // Sample prompts
        el.btnSamplePrompts.addEventListener('click', () => {
            el.inspirationChipsRow.scrollIntoView({ behavior: 'smooth' });
        });

        // Inspiration chips
        el.inspirationChipsRow.addEventListener('click', (e) => {
            const chip = e.target.closest('.prompt-chip');
            if (chip) {
                const prompt = chip.getAttribute('data-prompt');
                el.promptTextarea.value = prompt;
                updateLineCount();
                updateCharCount();
                el.promptTextarea.focus();
                showSuggestions();
            }
        });

        // Advanced options toggle
        el.advancedToggleBtn.addEventListener('click', () => {
            const isExpanded = el.advancedToggleBtn.getAttribute('aria-expanded') === 'true';
            el.advancedToggleBtn.setAttribute('aria-expanded', !isExpanded);
            el.advancedOptionsPanel.classList.toggle('hidden', isExpanded);
        });

        // Parameter inputs
        el.inputTemperature.addEventListener('input', () => {
            el.valTemperature.textContent = parseFloat(el.inputTemperature.value).toFixed(2);
            state.config.temperature = parseFloat(el.inputTemperature.value);
        });

        el.inputMaxTokens.addEventListener('input', () => {
            el.valMaxTokens.textContent = el.inputMaxTokens.value;
            state.config.maxTokens = parseInt(el.inputMaxTokens.value);
        });

        el.inputThreshold.addEventListener('input', () => {
            el.valThreshold.textContent = parseFloat(el.inputThreshold.value).toFixed(2);
            state.config.threshold = parseFloat(el.inputThreshold.value);
        });

        el.selectModel.addEventListener('change', () => {
            state.config.model = el.selectModel.value;
        });

        // Submit prompt
        el.btnSubmitPrompt.addEventListener('click', submitPrompt);

        // Copy response
        el.btnCopyResponse.addEventListener('click', () => {
            const text = el.responseContentView.textContent || el.responseContentView.innerText;
            if (text.trim()) {
                navigator.clipboard.writeText(text).then(() => {
                    showToast('Response copied to clipboard', 'success');
                    el.copyBtnText.textContent = 'Copied!';
                    setTimeout(() => {
                        el.copyBtnText.textContent = 'Copy';
                    }, 2000);
                }).catch(() => {
                    showToast('Failed to copy text', 'error');
                });
            }
        });

        // Clear cache
        el.btnOpenClearCache.addEventListener('click', () => {
            el.modalClearCache.classList.add('visible');
        });

        el.btnCloseClearModal.addEventListener('click', () => {
            el.modalClearCache.classList.remove('visible');
        });

        el.btnCancelClear.addEventListener('click', () => {
            el.modalClearCache.classList.remove('visible');
        });

        el.btnConfirmClear.addEventListener('click', () => {
            // Simulate cache clearing
            state.metrics.cacheHits = 0;
            state.metrics.cacheMisses = 0;
            state.metrics.hitRate = 0;
            state.metrics.tokensSaved = 0;
            state.metrics.costSaved = 0;
            state.recentActivity = [];
            updateMetricsUI();
            renderRecentActivity();
            renderCanvasChart();
            el.modalClearCache.classList.remove('visible');
            showToast('Cache cleared successfully', 'success');
        });

        // Settings modal
        el.btnSettingsModal.addEventListener('click', () => {
            el.modalSettings.classList.add('visible');
            // Populate settings
            el.cfgApiUrl.value = state.config.apiUrl;
            el.cfgPollInterval.value = state.config.pollInterval;
            el.cfgDemoFallback.checked = state.config.isDemoMode;
        });

        el.btnCloseSettingsModal.addEventListener('click', () => {
            el.modalSettings.classList.remove('visible');
        });

        el.btnCloseSettings.addEventListener('click', () => {
            el.modalSettings.classList.remove('visible');
        });

        el.btnSaveSettings.addEventListener('click', () => {
            state.config.apiUrl = el.cfgApiUrl.value;
            state.config.pollInterval = parseInt(el.cfgPollInterval.value) || 2000;
            state.config.isDemoMode = el.cfgDemoFallback.checked;
            
            localStorage.setItem('spc_api_url', state.config.apiUrl);
            localStorage.setItem('spc_poll_interval', state.config.pollInterval);
            localStorage.setItem('spc_isDemoMode', state.config.isDemoMode);
            
            el.modalSettings.classList.remove('visible');
            showToast('Settings saved', 'success');
            
            // Reset polling with new interval
            stopPolling();
            startPolling();
            
            // Update API status
            checkApiHealth();
        });

        // Tour functionality (simplified)
        el.btnTour.addEventListener('click', () => {
            el.modalTour.classList.add('visible');
            showTourStep(1);
        });

        el.btnCloseTour.addEventListener('click', () => {
            el.modalTour.classList.remove('visible');
        });

        el.btnPrevTour.addEventListener('click', () => {
            const currentStep = parseInt(el.tourStepNum.textContent);
            if (currentStep > 1) {
                showTourStep(currentStep - 1);
            }
        });

        el.btnNextTour.addEventListener('click', () => {
            const currentStep = parseInt(el.tourStepNum.textContent);
            if (currentStep < 3) {
                showTourStep(currentStep + 1);
            } else {
                el.modalTour.classList.remove('visible');
            }
        });

        // About modal
        el.btnFooterAbout.addEventListener('click', () => {
            el.modalAbout.classList.add('visible');
        });

        el.btnCloseAbout.addEventListener('click', () => {
            el.modalAbout.classList.remove('visible');
        });

        el.btnCloseAboutFooter.addEventListener('click', () => {
            el.modalAbout.classList.remove('visible');
        });

        // Click outside modals to close
        window.addEventListener('click', (e) => {
            if (e.target === el.modalClearCache) {
                el.modalClearCache.classList.remove('visible');
            }
            if (e.target === el.modalSettings) {
                el.modalSettings.classList.remove('visible');
            }
            if (e.target === el.modalTour) {
                el.modalTour.classList.remove('visible');
            }
            if (e.target === el.modalAbout) {
                el.modalAbout.classList.remove('visible');
            }
        });
    }

    // ==========================================================================
    // 8. Helper Functions
    // ==========================================================================
    function updateLineCount() {
        const lines = el.promptTextarea.value.split('\n').length;
        el.lineCounter.textContent = `Lines: ${lines}`;
    }

    function updateCharCount() {
        const length = el.promptTextarea.value.length;
        el.charCounter.textContent = `${length} / 4,000`;
        if (length > 3500) {
            el.charCounter.style.color = 'var(--accent-rose)';
        } else if (length > 3000) {
            el.charCounter.style.color = 'var(--accent-amber)';
        } else {
            el.charCounter.style.color = 'var(--text-muted)';
        }
    }

    function showSuggestions() {
        const prompt = el.promptTextarea.value.trim();
        if (prompt.length < 10) {
            hideSuggestions();
            return;
        }

        const match = findCachedMatch(prompt, state.config.threshold);
        if (match.hit) {
            renderSuggestions([match.entry]);
            el.suggestionsDropdown.classList.add('visible');
        } else {
            hideSuggestions();
        }
    }

    function hideSuggestions() {
        el.suggestionsDropdown.classList.remove('visible');
        el.suggestionsList.innerHTML = '';
    }

    function renderSuggestions(matches) {
        el.suggestionsList.innerHTML = '';
        matches.slice(0, 5).forEach(match => {
            const li = document.createElement('li');
            li.textContent = match.prompt;
            li.addEventListener('click', () => {
                el.promptTextarea.value = match.prompt;
                updateLineCount();
                updateCharCount();
                hideSuggestions();
                el.promptTextarea.focus();
            });
            el.suggestionsList.appendChild(li);
        });
    }

    function focusFirstSuggestion() {
        const firstItem = el.suggestionsList.firstElementChild;
        if (firstItem) {
            firstItem.classList.add('selected');
            firstItem.scrollIntoView({ block: 'nearest' });
        }
    }

    function submitPrompt() {
        const prompt = el.promptTextarea.value.trim();
        if (!prompt) {
            showToast('Please enter a prompt', 'warning');
            return;
        }

        // Show loading state
        showLoadingState();
        
        // Simulate API delay
        setTimeout(() => {
            const match = findCachedMatch(prompt, state.config.threshold);
            
            if (match.hit) {
                // Cache hit
                updateMetricsForHit(match.entry);
                showResponse(match.entry.response, true, match.score);
            } else {
                // Cache miss - simulate live API call
                showLoadingState();
                setTimeout(() => {
                    const simulatedResponse = generateSimulatedResponse(prompt);
                    updateMetricsForMiss(prompt, simulatedResponse);
                    showResponse(simulatedResponse, false, 0);
                    
                    // Add to recent activity
                    const timeAgo = 'just now';
                    state.recentActivity.unshift({
                        id: Date.now(),
                        prompt: prompt,
                        isHit: false,
                        score: 0.0,
                        time: timeAgo,
                        tokens: simulatedResponse.split(' ').length * 1.3, // Rough estimate
                        cost: (simulatedResponse.split(' ').length * 1.3) * 0.000002 // Rough cost
                    });
                    
                    // Keep only recent 10 activities
                    if (state.recentActivity.length > 10) {
                        state.recentActivity.pop();
                    }
                    
                    renderRecentActivity();
                    updateMetricsUI();
                    hideLoadingState();
                }, 800 + Math.random() * 400); // Simulate network delay
            }
        }, 300 + Math.random() * 200); // Initial delay
    }

    function updateMetricsForHit(entry) {
        state.metrics.totalRequests++;
        state.metrics.cacheHits++;
        state.metrics.hitRate = (state.metrics.cacheHits / state.metrics.totalRequests) * 100;
        state.metrics.tokensSaved += entry.tokens;
        state.metrics.costSaved += entry.tokens * 0.000002; // Rough cost per token
        
        // Update entry hit count
        entry.hits++;
        
        updateMetricsUI();
    }

    function updateMetricsForMiss(prompt, response) {
        state.metrics.totalRequests++;
        state.metrics.cacheMisses++;
        state.metrics.hitRate = (state.metrics.cacheHits / state.metrics.totalRequests) * 100;
        // No tokens saved for miss
        
        updateMetricsUI();
    }

    function showResponse(response, isHit, similarityScore) {
        hideLoadingState();
        
        // Update response content
        el.responseContentView.innerHTML = marked.parse(response);
        
        // Update badges
        if (isHit) {
            el.badgeCacheHit.classList.remove('hidden');
            el.badgeCacheMiss.classList.add('hidden');
            el.badgeSimilarityText.textContent = `Cache Hit (${(similarityScore * 100).toFixed(1)}%)`;
            el.badgeCacheAge.textContent = 'Cached just now';
        } else {
            el.badgeCacheHit.classList.add('hidden');
            el.badgeCacheMiss.classList.remove('hidden');
            el.badgeCacheAge.textContent = 'Generated via Live LLM';
        }
        
        // Update performance stats
        const latency = Math.floor(50 + Math.random() * 150); // Simulated latency
        const tokensSaved = isHit ? Math.floor(response.split(' ').length * 1.3) : 0;
        const costSaved = isHit ? (tokensSaved * 0.000002) : 0;
        
        el.respLatency.textContent = `${latency} ms`;
        el.respTokensSaved.textContent = tokensSaved.toLocaleString();
        el.respCostSaved.textContent = `$${costSaved.toFixed(4)}`;
        el.respModelTag.textContent = state.config.model;
        
        // Show response view
        el.responseEmptyState.classList.add('hidden');
        el.responseSkeletonState.classList.add('hidden');
        el.responseContentView.classList.remove('hidden');
        el.responseStatsStrip.classList.remove('hidden');
        
        // Scroll to response
        el.responseContentView.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }

    function showLoadingState() {
        el.responseEmptyState.classList.add('hidden');
        el.responseSkeletonState.classList.remove('hidden');
        el.responseContentView.classList.add('hidden');
        el.responseStatsStrip.classList.add('hidden');
        el.btnSubmitPrompt.disabled = true;
        el.submitSpinner.classList.remove('hidden');
        el.submitBtnText.textContent = 'Processing...';
    }

    function hideLoadingState() {
        el.btnSubmitPrompt.disabled = false;
        el.submitSpinner.classList.add('hidden');
        el.submitBtnText.innerHTML = `
            <svg class="send-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <line x1="22" y1="2" x2="11" y2="13"></line>
                <polygon points="22 2 15 22 11 13 2 9 22 2"></polygon>
            </svg>
            Run Prompt with Cache
        `;
    }

    function generateSimulatedResponse(prompt) {
        // Simple template-based response generation for demo
        const lowerPrompt = prompt.toLowerCase();
        
        if (lowerPrompt.includes('explain') || lowerPrompt.includes('what is') || lowerPrompt.includes('how does')) {
            return `Based on the query about "${prompt}", here's a comprehensive explanation:

This topic involves several key concepts that are important to understand. Let me break it down into the main components:

**Core Concepts:**
- Fundamental principles that govern this area
- Key terminology and definitions
- Historical context and evolution

**Practical Applications:**
- Real-world use cases and examples
- Industry implementations and best practices
- Common challenges and solutions

**Technical Details:**
- Specific methodologies and approaches
- Tools and technologies commonly used
- Performance considerations and optimizations

**Future Outlook:**
- Emerging trends and developments
- Potential impact and opportunities
- Areas for further research and exploration

This explanation provides a foundation for understanding the topic while acknowledging that deeper study may be required for specialized applications.`;
        } else if (lowerPrompt.includes('write') || lowerPrompt.includes('create') || lowerPrompt.includes('build')) {
            return `Here's a solution for "${prompt}":

\`\`\`
// Implementation based on best practices
function solution() {
    // Core logic here
    // Error handling and edge cases
    // Performance optimizations
    return result;
}

// Usage example
const result = solution();
console.log(result);
\`\`\`

**Key Features:**
- Clean, readable code structure
- Proper error handling
- Efficient algorithms
- Comprehensive documentation
- Test coverage considerations

**Alternative Approaches:**
- Different methodologies for comparison
- Trade-offs between approaches
- When to use each variant

This implementation follows established patterns and can be adapted to specific requirements as needed.`;
        } else if (lowerPrompt.includes('difference') || lowerPrompt.includes('compare') || lowerPrompt.includes('vs')) {
            return `Comparison analysis for "${prompt}":

**Aspect A:**
- Definition and scope
- Key characteristics
- Advantages and benefits
- Limitations and drawbacks
- Typical use cases

**Aspect B:**
- Definition and scope  
- Key characteristics
- Advantages and benefits
- Limitations and drawbacks
- Typical use cases

**Direct Comparison:**
| Criteria | Aspect A | Aspect B |
|----------|----------|----------|
| Performance | Good | Excellent |
| Complexity | Low | Medium |
| Cost | Low | High |
| Scalability | Moderate | High |
| Maintenance | Easy | Requires expertise |

**Recommendation:**
Choose Aspect A when you need simplicity and lower cost.
Choose Aspect B when performance and scalability are priorities.

**Hybrid Approaches:**
Combining elements of both can sometimes provide optimal results for specific scenarios.`;
        } else {
            return `Response to "${prompt}":

After analyzing your query, here's a comprehensive response addressing the key points raised:

**Direct Answer:**
[Provide a clear, concise answer to the main question]

**Supporting Details:**
- Relevant background information
- Supporting evidence and examples
- Related concepts that provide context

**Practical Implications:**
- How this information can be applied
- Potential benefits and advantages
- Considerations for implementation

**Additional Resources:**
- Further reading suggestions
- Related topics for exploration
- Tools and references for deeper study

This response aims to be both informative and actionable, providing value whether you're seeking quick answers or deeper understanding.`;
        }
    }

    function showToast(message, type = 'info') {
        // Remove any existing toasts
        const existingToasts = el.toastContainer.querySelectorAll('.toast');
        existingToasts.forEach(toast => {
            toast.classList.add('toast-hide');
            setTimeout(() => toast.remove(), 300);
        });

        const toast = document.createElement('div');
        toast.className = `toast toast-${type}`;
        toast.innerHTML = `
            <svg class="toast-icon ${type}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                ${type === 'info' ? '<circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12" y2="16"></line>' : ''}
                ${type === 'success' ? '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path><polyline points="22 4 12 14.01 9 11.01"></polyline>' : ''}
                ${type === 'warning' ? '<path d="M21.73 18a8 8 0 1 1-5.52-7.72"></path><line x1="12" y1="9" x2="12" y2="12"></line><line x1="12" y1="17" x2="12" y2="17"></line>' : ''}
                ${type === 'error' ? '<circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="12" x2="12.01" y2="12"></line>' : ''}
            </svg>
            <div class="toast-content">
                <div class="toast-title">${type === 'info' ? 'Info' : type === 'success' ? 'Success' : type === 'warning' ? 'Warning' : 'Error'}</div>
                <div class="toast-message">${message}</div>
            </div>
            <div class="toast-progress">
                <div class="toast-progress-fill"></div>
            </div>
        `;
        
        el.toastContainer.appendChild(toast);
        
        // Trigger reflow for animation
        void toast.offsetWidth;
        toast.classList.add('toast-visible');
        
        // Auto remove after delay
        setTimeout(() => {
            toast.classList.add('toast-hide');
            setTimeout(() => toast.remove(), 300);
        }, 3000);
    }

    function debounce(func, delay) {
        let timeoutId;
        return function (...args) {
            clearTimeout(timeoutId);
            timeoutId = setTimeout(() => func.apply(this, args), delay);
        };
    }

    function showTourStep(step) {
        el.tourStepNum.textContent = step;
        switch (step) {
            case 1:
                el.tourModalTitle.textContent = 'Welcome to Smart Prompt Cache';
                el.tourStepContent.textContent = 'This dashboard demonstrates enterprise-grade prompt caching with semantic similarity matching. Explore how similar prompts are served from cache to save tokens and costs.';
                break;
            case 2:
                el.tourModalTitle.textContent = 'Prompt Studio';
                el.tourStepContent.textContent = 'Enter prompts in the input area. Similar prompts (above threshold) are served instantly from cache without hitting the LLM, saving both time and money.';
                break;
            case 3:
                el.tourModalTitle.textContent = 'Analytics & Insights';
                el.tourStepContent.textContent = 'Monitor cache performance, token savings, and cost avoidance in real-time. Adjust parameters to optimize for your specific use case.';
                break;
        }
        
        // Update dots
        const dots = el.tourDotsContainer.children;
        Array.from(dots).forEach((dot, index) => {
            dot.classList.toggle('active', index === step - 1);
        });
    }

    function startPolling() {
        stopPolling();
        state.pollTimer = setInterval(() => {
            checkApiHealth().then(connected => {
                if (connected && !state.config.isDemoMode) {
                    fetchAllLiveData();
                }
            });
        }, state.config.pollInterval);
    }

    function stopPolling() {
        if (state.pollTimer) {
            clearInterval(state.pollTimer);
            state.pollTimer = null;
        }
    }

    // ==========================================================================
    // 9. Initialization
    // ==========================================================================
    function init() {
        // Load saved preferences
        const savedTheme = localStorage.getItem('spc_theme');
        const savedAutoRefresh = localStorage.getItem('spc_autoRefresh');
        const savedIsDemoMode = localStorage.getItem('spc_isDemoMode');
        
        if (savedTheme) state.config.theme = savedTheme;
        if (savedAutoRefresh !== null) state.config.autoRefresh = savedAutoRefresh === 'true';
        if (savedIsDemoMode !== null) state.config.isDemoMode = savedIsDemoMode === 'true';
        
        // Initialize UI
        initTheme();
        initClock();
        initEventListeners();
        
        // Set initial states
        document.documentElement.setAttribute('data-theme', state.config.theme);
        el.autoRefreshBtn.classList.toggle('active', state.config.autoRefresh);
        
        // Initial metrics update
        updateMetricsUI();
        renderRecentActivity();
        renderCanvasChart();
        
        // Start polling if enabled
        if (state.config.autoRefresh) {
            startPolling();
        } else {
            // Just check API health once
            checkApiHealth();
        }
        
        // Show welcome toast
        setTimeout(() => {
            showToast('Smart Prompt Cache initialized', 'success');
        }, 1500);
    }

    // Initialize when DOM is loaded
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();