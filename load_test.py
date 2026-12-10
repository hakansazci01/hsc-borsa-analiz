"""
HSC Borsa Analiz - Load Test Script (Locust)

Çalıştırma:
    pip install locust
    locust -f load_test.py --host=http://localhost:8000

Web UI: http://localhost:8089
"""

from locust import HttpUser, between, task


class APIUser(HttpUser):
    """API endpoint load test user"""
    wait_time = between(1, 3)

    def on_start(self):
        """Called when a user starts"""
        # Test health endpoint first
        response = self.client.get("/health")
        if response.status_code != 200:
            print(f"Health check failed: {response.status_code}")

    @task(5)
    def health_check(self):
        """Health endpoint - most frequent"""
        self.client.get("/health", name="/health")

    @task(3)
    def health_ready(self):
        """Readiness check"""
        self.client.get("/health/ready", name="/health/ready")

    @task(2)
    def get_overview(self):
        """System overview"""
        self.client.get("/overview", name="/overview")

    @task(2)
    def get_portfolio(self):
        """Portfolio snapshot"""
        self.client.get("/portfolio", name="/portfolio")

    @task(1)
    def get_decisions(self):
        """Decision audit trail"""
        self.client.get("/decisions?limit=20", name="/decisions")

    @task(1)
    def get_history(self):
        """Run history"""
        self.client.get("/history?limit=50", name="/history")

    @task(1)
    def get_metrics(self):
        """Latency metrics"""
        self.client.get("/metrics", name="/metrics")

    @task(1)
    def get_suggestions(self):
        """Parameter suggestions"""
        self.client.get("/suggestions?limit=20", name="/suggestions")


class StreamlitUser(HttpUser):
    """Streamlit frontend load test user"""
    wait_time = between(2, 5)
    host = "http://localhost:8501"

    @task(3)
    def streamlit_health(self):
        """Streamlit health endpoint"""
        self.client.get("/_stcore/health", name="/_stcore/health")

    @task(2)
    def streamlit_main(self):
        """Main Streamlit page"""
        self.client.get("/", name="/streamlit")


class WebSocketUser(HttpUser):
    """WebSocket load test user"""
    wait_time = between(5, 10)

    def on_start(self):
        import websocket
        try:
            self.ws = websocket.create_connection("ws://localhost:8000/ws")
        except Exception as e:
            print(f"WS connection failed: {e}")
            self.ws = None

    def on_stop(self):
        if self.ws:
            self.ws.close()

    @task(1)
    def ws_echo(self):
        """WebSocket echo test"""
        if not self.ws:
            return
        try:
            import time
            msg = f"ping-{time.time()}"
            self.ws.send(msg)
            response = self.ws.recv()
            assert "echo" in response
        except Exception as e:
            print(f"WS error: {e}")
            self.ws = None
