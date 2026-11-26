# LogCluster — Demonstration & Walkthrough Guide

Follow this step-by-step guide to run a live demonstration of LogCluster.

---

## Step 1: Launch the Services
Open two terminal windows:

**Terminal 1 (Backend):**
```powershell
cd LogCluster/backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
*Backend is live at `http://localhost:8000` with Swagger documentation at `/api/v1/docs`.*

**Terminal 2 (Frontend):**
```powershell
cd LogCluster/frontend
npm run dev
```
*Frontend is live at `http://localhost:5173`.*

---

## Step 2: Instant Sample Data Initialization
1. Open `http://localhost:5173` in your browser.
2. If datasets are not already loaded, click the **"Load Sample Datasets"** button in the top navigation bar.
3. Three realistic enterprise datasets are immediately seeded:
   - **Synthetic Auth Service Logs** (1,000 logs: brute-force attack burst, HMAC token tampering).
   - **Synthetic E-Commerce Microservices** (900 JSONL events: DB connection pool exhaustion, payment timeouts).
   - **Synthetic Nginx Access Logs** (1,100 logs: path traversal, SQL injection probes, 502 bad gateway).

---

## Step 3: Explore the Overview Dashboard
1. Select **Synthetic Auth Service Logs** in the active dataset dropdown.
2. View real-time KPI metrics:
   - Total Ingested Logs: `1,000`
   - Active Services & Discovered Clusters
   - Log Severity Breakdown (Bar chart)
   - Service Event Distribution
   - Top Ranked Unusual Events table

---

## Step 4: Search & Inspect in Log Explorer
1. Navigate to **Log Explorer** in the left sidebar.
2. Click on any log row to expand the **Detail Inspector**:
   - Compare the **Raw Log Message** against the **Normalized Wildcard Template** (`<*>` tokens).
   - Click **"Copy Raw"** to copy text to clipboard.
3. Test Search & Filters:
   - Type `admin` or `token` in the search box and click Search.
   - Toggle `.* Regex` mode and search `(CRITICAL|ERROR).*failed`.
   - Filter by severity `ERROR` or toggle **"Anomalies Only"** to isolate flagged records.

---

## Step 5: Run Clustering in Cluster Intelligence
1. Navigate to **Cluster Intelligence**.
2. Under Model Execution Parameters:
   - Select **K-Means**, set $k=5$, and click **Run Clustering**.
   - Observe live metrics: Silhouette Score (~0.31), Davies-Bouldin Index, Execution Time (~500 ms).
   - Inspect the **Discovered Cluster Profiles** cards to view the representative template and top n-gram keywords for each cluster.
3. Switch algorithm to **DBSCAN**:
   - Set $\epsilon = 0.35$, Min Samples = 3, click **Run Clustering**.
   - Notice the noise points (-1) segregated from dense core clusters.

---

## Step 6: Investigate Anomalies in Anomaly Center
1. Navigate to **Anomaly Center**.
2. Note the **Statistical Anomaly Notice** explaining why statistical divergence requires domain context.
3. Select **Isolation Forest** (Contamination = 5%) and click **Run Anomaly Detection**.
4. Review the **Ranked Suspicious Events** list:
   - The top anomalies display scores $> 85\%$.
   - Select an anomaly: the right-hand **Inspector** displays the suspiciousness gauge, model explanation, message preview, and template abstraction.

---

## Step 7: Benchmark in Model Comparison Lab
1. Navigate to **Model Comparison Lab**.
2. Click **"Run Full Benchmark (All 5 Models)"**.
3. Watch the system sequentially execute:
   1. K-Means
   2. DBSCAN
   3. Hierarchical Agglomerative
   4. Isolation Forest
   5. Local Outlier Factor
4. Inspect the resulting side-by-side **Comparison Matrix** with real Silhouette, Davies-Bouldin, Calinski-Harabasz, and execution runtimes.

---

## Step 8: Visualize 2D Manifolds in Visualization Studio
1. Navigate to **Visualization Studio**.
2. View the 2D TruncatedSVD projection.
3. Switch color mode between **Cluster**, **Anomaly**, and **Severity**.
4. Switch projection method to **t-SNE** (Perplexity = 30) and click **Compute 2D Projection** to view non-linear cluster neighborhoods.
5. Hover over any point to preview the log line, or click to inspect it in the drawer.

---

## Step 9: Export Reports
1. Navigate to **Reports & Exports**.
2. Click **"Download PDF"** to open a professionally formatted multi-page PDF intelligence report generated dynamically via ReportLab.
3. Click **"Export CSV"** to download the complete labeled dataset with cluster and anomaly columns.
4. Click **"Export JSON"** to export the structured analytics payload.
