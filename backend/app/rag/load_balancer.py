"""
AI Traffic Load Balancer & Fair Request Scheduler.

Algorithms implemented:
- Round-Robin (RR): evenly rotates requests across healthy endpoints / API keys.
- Weighted Round-Robin (WRR): smooth weighted distribution proportional to node weights.
- Least-Connections (LC): routes to the healthy node with the fewest active in-flight calls.
- Adaptive Latency-Aware (EWMA): combines active connections with EWMA latency score.
- Per-Node Circuit Breaker: Closed -> Open -> Half-Open automatic isolation & recovery.
- Fair Per-User Round-Robin Scheduler (DRR/RR Queue): prevents one heavy user from starving others.
"""
import logging
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable, Deque, Dict, List, Optional, Tuple

logger = logging.getLogger("app.ai_balancer")


@dataclass
class BackendNode:
    """Represents one logical LLM endpoint or API key slot (secret stored internally, never exposed)."""
    node_id: str
    provider: str
    target: str  # URL (for Ollama) or API key (for Gemini) — NEVER returned in stats
    weight: int = 1
    current_weight: int = 0
    active_requests: int = 0
    total_requests: int = 0
    success_count: int = 0
    failure_count: int = 0
    consecutive_failures: int = 0
    circuit_state: str = "closed"  # closed | open | half_open
    opened_at: float = 0.0
    ewma_latency_ms: float = 0.0
    last_error: Optional[str] = None
    last_used_at: float = 0.0

    def is_available(self, now: float, cooldown_seconds: float) -> bool:
        if self.circuit_state == "closed":
            return True
        if self.circuit_state == "open":
            if (now - self.opened_at) >= cooldown_seconds:
                self.circuit_state = "half_open"
                return True
            return False
        # half_open: allow a single probe request at a time
        return self.active_requests == 0

    def to_public_dict(self) -> Dict[str, Any]:
        """Safe telemetry snapshot with NO secrets or raw API keys."""
        return {
            "node_id": self.node_id,
            "provider": self.provider,
            "weight": self.weight,
            "circuit_state": self.circuit_state,
            "active_requests": self.active_requests,
            "total_requests": self.total_requests,
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "consecutive_failures": self.consecutive_failures,
            "ewma_latency_ms": round(self.ewma_latency_ms, 2),
            "last_error": self.last_error,
        }


class AILoadBalancer:
    """Thread-safe multi-algorithm load balancer with circuit breaking for LLM backends."""

    VALID_STRATEGIES = {"round_robin", "weighted_round_robin", "least_connections", "adaptive"}

    def __init__(
        self,
        pool_name: str,
        strategy: str = "round_robin",
        failure_threshold: int = 3,
        cooldown_seconds: float = 30.0,
    ):
        self.pool_name = pool_name
        self.strategy = strategy if strategy in self.VALID_STRATEGIES else "round_robin"
        self.failure_threshold = max(1, failure_threshold)
        self.cooldown_seconds = max(1.0, cooldown_seconds)
        self._lock = threading.Lock()
        self._nodes: List[BackendNode] = []
        self._rr_index = 0
        self._config_signature: Optional[Tuple[Any, ...]] = None

    def sync_nodes(
        self,
        entries: List[Tuple[str, str, str, int]],
        strategy: Optional[str] = None,
        failure_threshold: Optional[int] = None,
        cooldown_seconds: Optional[float] = None,
    ) -> None:
        """
        Synchronize backend pool without resetting healthy telemetry unless config changes.
        entries: list of (node_id, provider, target, weight)
        """
        sig = tuple(entries)
        with self._lock:
            if strategy and strategy in self.VALID_STRATEGIES:
                self.strategy = strategy
            if failure_threshold is not None:
                self.failure_threshold = max(1, failure_threshold)
            if cooldown_seconds is not None:
                self.cooldown_seconds = max(1.0, cooldown_seconds)

            if sig == self._config_signature:
                return

            existing = {n.node_id: n for n in self._nodes}
            new_nodes: List[BackendNode] = []
            for node_id, provider, target, weight in entries:
                prev = existing.get(node_id)
                if prev and prev.target == target and prev.provider == provider:
                    prev.weight = max(1, weight)
                    new_nodes.append(prev)
                else:
                    new_nodes.append(
                        BackendNode(
                            node_id=node_id,
                            provider=provider,
                            target=target,
                            weight=max(1, weight),
                        )
                    )
            self._nodes = new_nodes
            self._rr_index = 0
            self._config_signature = sig

    def select_node(self, exclude_ids: Optional[set] = None) -> Optional[BackendNode]:
        """Select next healthy backend node using the configured balancing algorithm and mark it active."""
        exclude = exclude_ids or set()
        now = time.monotonic()

        with self._lock:
            if not self._nodes:
                return None

            candidates = [
                n for n in self._nodes
                if n.node_id not in exclude and n.is_available(now, self.cooldown_seconds)
            ]

            # If all circuits are open, fall back to least-recently-failed non-excluded node
            if not candidates:
                non_excluded = [n for n in self._nodes if n.node_id not in exclude]
                if not non_excluded:
                    return None
                candidates = [min(non_excluded, key=lambda n: n.opened_at)]

            chosen = self._pick_by_strategy_locked(candidates)
            chosen.active_requests += 1
            chosen.total_requests += 1
            chosen.last_used_at = now
            return chosen

    def _pick_by_strategy_locked(self, candidates: List[BackendNode]) -> BackendNode:
        if len(candidates) == 1:
            return candidates[0]

        if self.strategy == "least_connections":
            # Tie-break by round-robin position
            min_active = min(n.active_requests for n in candidates)
            tied = [n for n in candidates if n.active_requests == min_active]
            chosen = tied[self._rr_index % len(tied)]
            self._rr_index = (self._rr_index + 1) % max(1, len(self._nodes))
            return chosen

        if self.strategy == "weighted_round_robin":
            # Nginx smooth weighted round-robin algorithm
            total_weight = sum(n.weight for n in candidates)
            for n in candidates:
                n.current_weight += n.weight
            chosen = max(candidates, key=lambda n: n.current_weight)
            chosen.current_weight -= total_weight
            return chosen

        if self.strategy == "adaptive":
            # Combines in-flight load and EWMA latency (ms), favoring healthy fast nodes
            def score(n: BackendNode) -> float:
                latency_term = n.ewma_latency_ms if n.ewma_latency_ms > 0 else 500.0
                return ((n.active_requests + 1) * latency_term) / max(1, n.weight)

            return min(candidates, key=score)

        # Default: Strict Round-Robin across healthy candidates
        chosen = candidates[self._rr_index % len(candidates)]
        self._rr_index = (self._rr_index + 1) % len(candidates)
        return chosen

    def record_result(
        self,
        node: BackendNode,
        success: bool,
        latency_ms: float,
        error: Optional[str] = None,
        trip_immediately: bool = False,
    ) -> None:
        """Release active slot, update EWMA latency, and transition circuit breaker state."""
        alpha = 0.25  # EWMA smoothing factor
        now = time.monotonic()
        with self._lock:
            node.active_requests = max(0, node.active_requests - 1)
            if node.ewma_latency_ms <= 0:
                node.ewma_latency_ms = max(1.0, latency_ms)
            else:
                node.ewma_latency_ms = (alpha * max(1.0, latency_ms)) + ((1.0 - alpha) * node.ewma_latency_ms)

            if success:
                node.success_count += 1
                node.consecutive_failures = 0
                node.last_error = None
                if node.circuit_state in ("open", "half_open"):
                    logger.info(f"[{self.pool_name}] Circuit CLOSED for {node.node_id} (recovered).")
                node.circuit_state = "closed"
            else:
                node.failure_count += 1
                node.consecutive_failures += 1
                node.last_error = error[:120] if error else "error"
                if (
                    trip_immediately
                    or node.circuit_state == "half_open"
                    or node.consecutive_failures >= self.failure_threshold
                ):
                    node.circuit_state = "open"
                    node.opened_at = now
                    logger.warning(
                        f"[{self.pool_name}] Circuit OPENED for {node.node_id} "
                        f"after {node.consecutive_failures} failure(s): {node.last_error}"
                    )

    def node_count(self) -> int:
        with self._lock:
            return len(self._nodes)

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "pool": self.pool_name,
                "strategy": self.strategy,
                "failure_threshold": self.failure_threshold,
                "cooldown_seconds": self.cooldown_seconds,
                "total_nodes": len(self._nodes),
                "healthy_nodes": sum(1 for n in self._nodes if n.circuit_state != "open"),
                "nodes": [n.to_public_dict() for n in self._nodes],
            }

    def reset(self) -> None:
        with self._lock:
            self._nodes.clear()
            self._rr_index = 0
            self._config_signature = None


class _QueueTicket:
    def __init__(self, user_key: str):
        self.user_key = user_key
        self.event = threading.Event()
        self.granted = False
        self.cancelled = False


class FairAIRequestQueue:
    """
    Fair Per-User Round-Robin Request Queue (anti-starvation scheduler).

    Ensures a single user firing many concurrent prompts cannot monopolize AI capacity;
    pending requests are dispatched in strict round-robin order across active user queues.
    """

    def __init__(self, max_concurrent: int = 16, max_queue_size: int = 200):
        self.max_concurrent = max(1, max_concurrent)
        self.max_queue_size = max(1, max_queue_size)
        self._lock = threading.Lock()
        self._active_slots = 0
        self._user_order: Deque[str] = deque()
        self._user_queues: Dict[str, Deque[_QueueTicket]] = {}
        self._queued_count = 0
        self._total_dispatched = 0
        self._total_enqueued = 0
        self._total_timeouts = 0
        self._total_rejected = 0

    def configure(self, max_concurrent: int, max_queue_size: Optional[int] = None) -> None:
        with self._lock:
            self.max_concurrent = max(1, max_concurrent)
            if max_queue_size is not None:
                self.max_queue_size = max(1, max_queue_size)

    def acquire(self, user_key: str, timeout_seconds: float = 30.0) -> Tuple[bool, str]:
        """
        Acquire a fair execution slot for `user_key`.
        Returns (acquired, reason).
        """
        with self._lock:
            if self._active_slots < self.max_concurrent and self._queued_count == 0:
                self._active_slots += 1
                self._total_dispatched += 1
                return True, "immediate"

            if self._queued_count >= self.max_queue_size:
                self._total_rejected += 1
                return False, "queue_full"

            ticket = _QueueTicket(user_key)
            q = self._user_queues.get(user_key)
            if q is None:
                q = deque()
                self._user_queues[user_key] = q
                self._user_order.append(user_key)
            q.append(ticket)
            self._queued_count += 1
            self._total_enqueued += 1

        signaled = ticket.event.wait(timeout=max(0.05, timeout_seconds))
        with self._lock:
            if ticket.granted:
                return True, "queued"
            # Timed out before dispatch — mark cancelled so release() skips it
            ticket.cancelled = True
            self._total_timeouts += 1
            if self._queued_count > 0:
                self._queued_count -= 1
            return False, "timeout" if not signaled else "cancelled"

    def release(self) -> None:
        """Release a slot and immediately wake the next user's ticket in round-robin order."""
        with self._lock:
            self._active_slots = max(0, self._active_slots - 1)
            self._dispatch_next_locked()

    def _dispatch_next_locked(self) -> None:
        while self._active_slots < self.max_concurrent and self._user_order:
            uid = self._user_order.popleft()
            q = self._user_queues.get(uid)
            if not q:
                self._user_queues.pop(uid, None)
                continue

            ticket = None
            while q:
                candidate = q.popleft()
                if not candidate.cancelled:
                    ticket = candidate
                    break

            if q:
                # Re-append user to the back of the rotation so other users get fair turns
                self._user_order.append(uid)
            else:
                self._user_queues.pop(uid, None)

            if ticket is not None:
                self._queued_count = max(0, self._queued_count - 1)
                self._active_slots += 1
                self._total_dispatched += 1
                ticket.granted = True
                ticket.event.set()

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "max_concurrent": self.max_concurrent,
                "active_slots": self._active_slots,
                "queued_requests": self._queued_count,
                "queued_users": len(self._user_order),
                "total_dispatched": self._total_dispatched,
                "total_enqueued": self._total_enqueued,
                "total_timeouts": self._total_timeouts,
                "total_rejected": self._total_rejected,
            }

    def reset(self) -> None:
        with self._lock:
            self._active_slots = 0
            self._user_order.clear()
            self._user_queues.clear()
            self._queued_count = 0
            self._total_dispatched = 0
            self._total_enqueued = 0
            self._total_timeouts = 0
            self._total_rejected = 0


def parse_weighted_entries(
    raw_csv: str,
    fallback_single: str,
    provider: str,
    prefix: str,
) -> List[Tuple[str, str, str, int]]:
    """
    Parse comma-separated backend entries with optional `|weight` suffix.
    Example: 'http://node1:11434|2,http://node2:11434|1' or 'keyA,keyB,keyC'.
    """
    source = (raw_csv or "").strip() or (fallback_single or "").strip()
    if not source:
        return []

    entries: List[Tuple[str, str, str, int]] = []
    for idx, token in enumerate(source.split(","), start=1):
        cleaned = token.strip()
        if not cleaned:
            continue
        weight = 1
        target = cleaned
        if "|" in cleaned:
            parts = cleaned.rsplit("|", 1)
            target = parts[0].strip()
            try:
                weight = max(1, int(parts[1].strip()))
            except ValueError:
                weight = 1
        if target:
            entries.append((f"{prefix}-{idx}", provider, target, weight))
    return entries


# Global process-level balancers & fair scheduler
gemini_balancer = AILoadBalancer(pool_name="gemini", strategy="round_robin")
ollama_balancer = AILoadBalancer(pool_name="ollama", strategy="round_robin")
ai_fair_queue = FairAIRequestQueue(max_concurrent=16, max_queue_size=200)
