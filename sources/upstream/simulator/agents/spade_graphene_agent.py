# spade_graphene_agent implements SPADE (Scheduling and Provisioning for Adaptive DAG Execution)
# on top of the Graphene scheduler.

import numpy as np
from agents.agent import Agent

class GrapheneSPADEAgent(Agent):
    """
    SPADE wrapper on top of a Graphene-style heuristic.
    - We compute a Graphene-like score per frontier node.
    - Softmax to a probability distribution over valid nodes.
    - Sample a node, compute relative importance r, and compare
      current carbon s(t) to Ψ_γ(r) computed with [L, U] bounds
      over a short look-ahead window. If s(t) > Ψ_γ(r), defer.

    Returns (node, use_exec, carbon_aware_flag).
    """

    def __init__(self,
                 exec_cap=None,
                 eta=0.3,
                 sigma=0.1,
                 gamma=0.5,
                 carbon_schedule=None,
                 sample_temperature=1.0):
        """
        Args:
            exec_cap: Optional per-job cap on executors this agent will hand out (int or None).
            eta:      Weight on packing term in [0,1].
            sigma:    Small bonus for staying on source_job to reduce move overhead.
            gamma:    SPADE signal-awareness parameter (higher => more deferral at high signal).
            carbon_schedule: dict[int->float] of {time_ms -> carbon_intensity}.
            sample_temperature: softmax temperature for node sampling (SPADE Alg. 1).
        """
        super().__init__()
        self.exec_cap = 25
        self.eta = eta
        self.sigma = sigma
        self.gamma = gamma
        self.carbon_schedule = carbon_schedule or {}
        self.tau = float(sample_temperature)

        # tracks how many executors we've handed to each job in the current scheduling loop
        self.exec_map = {}

        # counters (optional, useful for debugging)
        self.num_actions = 0
        self.num_deferred = 0

    # ---------------- utils ----------------

    def _update_exec_map(self, job_dags):
        # Keep exec_map in sync with live jobs
        for j in job_dags:
            if j not in self.exec_map:
                self.exec_map[j] = 0
        for j in list(self.exec_map):
            if j not in job_dags:
                del self.exec_map[j]

    @staticmethod
    def _remaining_work(job_dag):
        work = 0.0
        for node in job_dag.nodes:
            rem = node.num_tasks - node.next_task_idx
            if rem > 0:
                work += rem * node.tasks[-1].duration
        return work

    @staticmethod
    def _softmax(x, tau=1.0):
        if len(x) == 0:
            return np.array([])
        x = np.asarray(x, dtype=np.float64)
        # numerical stability
        z = (x - np.max(x)) / max(1e-12, tau)
        e = np.exp(z)
        p = e / np.sum(e)
        return p

    def _get_carbon_intensity(self, current_time_ms):
        """
        Return (current_carbon, L, U) where L/U are the min/max
        over a short look-ahead window (next 48 slots, if available).
        """
        if not self.carbon_schedule:
            # Fallback: neutral values that effectively disable deferral
            return 0.0, 0.0, 1.0

        # pick the latest key <= current time
        keys_le = [k for k in self.carbon_schedule.keys() if k <= current_time_ms]
        if keys_le:
            base_t = max(keys_le)
        else:
            base_t = min(self.carbon_schedule.keys())

        current_carbon = self.carbon_schedule.get(base_t, list(self.carbon_schedule.values())[0])

        # future window (including base_t), up to 48 slots
        fut_keys = sorted([k for k in self.carbon_schedule.keys() if k >= base_t])
        if len(fut_keys) > 48:
            fut_keys = fut_keys[:48]

        if fut_keys:
            fut_vals = [self.carbon_schedule[k] for k in fut_keys]
            L = float(min(fut_vals))
            U = float(max(fut_vals))
        else:
            # degenerate: use backup as both L/U
            L = 280
            U = 400

        return float(current_carbon), L, U

    def _psi_gamma(self, r, L, U):
        """
        Threshold Ψ_γ(r) using window bounds L=s_min, U=s_max.
        Matches the exponential form: convex combo + rising term in r.
        """
        g = float(self.gamma)
        # convex combination between L and U
        convex = g * L + (1.0 - g) * U
        if g <= 0.0:
            # signal-agnostic: always schedule
            return U
        # exponential rise from convex towards U as r -> 1
        top = np.exp(g * r) - 1.0
        bot = max(1e-12, (np.exp(g) - 1.0))
        return convex + (U - convex) * (top / bot)

    # ---------------- main policy ----------------

    def get_action(self, obs):
        """
        Returns: (node, use_exec, carbon_aware_flag)
        - If we defer per SPADE, returns (None, num_source_exec, True)
        - Otherwise, returns (best_node, use_exec>=1, False)
        """
        self.num_actions += 1

        # Unpack observation (note: current_time is needed for SPADE)
        job_dags, source_job, num_source_exec, \
        frontier_nodes, executor_limits, \
        exec_commit, moving_executors, action_map, current_time = obs

        # If nothing to assign, or no free executors
        if num_source_exec <= 0 or len(frontier_nodes) == 0:
            return None, num_source_exec, False

        # Keep per-job handout map in sync
        self._update_exec_map(job_dags)

        # ----- SRPT term (job-level) with min-max normalization -----
        job_work = {j: self._remaining_work(j) for j in job_dags}
        if len(job_work) > 1:
            vals = list(job_work.values())
            vmin, vmax = min(vals), max(vals)
            denom = (vmax - vmin) if vmax > vmin else 1.0
        else:
            vmin, denom = 0.0, 1.0
        # normalize so smaller remaining work -> closer to 1.0
        srpt_score = {j: 1.0 - ((job_work[j] - vmin) / denom) for j in job_dags}

        # ----- score all valid frontier nodes (Graphene-style) -----
        cand_nodes = []
        cand_scores = []
        cand_usable = []

        for node in frontier_nodes:
            j = node.job_dag

            rem_tasks = node.num_tasks - node.next_task_idx
            committed = exec_commit.node_commit.get(node, 0)
            in_flight = moving_executors.count(node)

            usable = rem_tasks - committed - in_flight
            usable = min(usable, num_source_exec)
            usable = min(usable, self.exec_cap)

            if usable <= 0:
                continue

            # packing term: prefer nodes that can absorb the current free executors
            pack_frac = float(usable) / float(max(1, num_source_exec))
            # stickiness bonus
            stickiness = 1.0 if (j is source_job) else 0.0

            score = self.eta * pack_frac + (1.0 - self.eta) * srpt_score[j] + self.sigma * stickiness

            cand_nodes.append(node)
            cand_scores.append(score)
            cand_usable.append(int(max(1, usable)))

        if not cand_nodes:
            # nothing valid; finish this scheduling event
            return None, num_source_exec, False

        # ----- SPADE: sample a node per softmax over scores -----
        probs = self._softmax(cand_scores, tau=self.tau)
        idx = int(np.random.choice(len(cand_nodes), p=probs))

        chosen = cand_nodes[idx]
        p_chosen = float(probs[idx])
        p_max = float(np.max(probs))
        rel_imp = p_chosen / max(1e-12, p_max)

        # ----- compare current carbon to Ψ_γ(rel_imp) -----
        curr_CI, L, U = self._get_carbon_intensity(float(current_time))
        thr = self._psi_gamma(rel_imp, L, U)

        if curr_CI > thr:
            # Defer: label carbon-aware=True so env can treat this as an idle step if applicable
            self.num_deferred += 1
            return None, num_source_exec, True

        # ----- schedule chosen node -----
        # recompute usable to be safe (state could have changed); clamp at least 1
        rem_tasks = chosen.num_tasks - chosen.next_task_idx
        committed = exec_commit.node_commit.get(chosen, 0)
        in_flight = moving_executors.count(chosen)
        usable_now = rem_tasks - committed - in_flight
        usable_now = min(usable_now, num_source_exec)
        usable_now = min(usable_now, self.exec_cap)
        use_exec_init = int(max(1, usable_now))

        # SPADE parallelism scaling: scale down at high signal
        scaled = use_exec_init * min(np.exp(self.gamma * (L - curr_CI)), (1 - min(0.9, self.gamma)))
        diff = use_exec_init - min(int(np.ceil(scaled)), use_exec_init)
        use_exec = max(int(use_exec_init - self.gamma * diff), 1)

        # bookkeep per-job usage so we don't exceed an optional cap within this scheduling event
        self.exec_map[chosen.job_dag] = self.exec_map.get(chosen.job_dag, 0) + use_exec

        return chosen, use_exec, False