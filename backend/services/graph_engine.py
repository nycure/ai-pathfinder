import json
import math
import os
import networkx as nx
from typing import Any, Callable, Dict, List, Optional, Tuple


_FOUNDATIONAL_CUES = (
    "basic", "basics", "fundamental", "fundamentals", "intro", "introduction",
    "primer", "syntax", "setup", "foundation", "foundations", "math",
    "algebra", "calculus", "probability", "statistics", "core", "beginner",
)
_ADVANCED_CUES = (
    "advanced", "production", "distributed", "deployment", "deploy",
    "scaling", "optimization", "finetuning", "fine-tuning", "capstone",
    "architecture", "orchestration", "kubernetes", "enterprise", "mlops",
)


class SkillGraphEngine:
    _embedding_fn = None

    def __init__(self, taxonomy_path: str = None):
        if taxonomy_path is None:
            # Default to the data directory
            current_dir = os.path.dirname(os.path.abspath(__file__))
            taxonomy_path = os.path.join(current_dir, "..", "data", "skill_taxonomy.json")
            
        self.taxonomy_path = taxonomy_path
        self.graph = nx.DiGraph()
        self.last_cycle_report: Dict[str, Any] = {
            "had_cycles": False,
            "sccs_detected": 0,
            "removed_edges": [],
            "tier1_rounds": 0,
            "tier2_pruned_count": 0,
            "is_acyclic": True,
        }
        self._load_taxonomy()

    def _load_taxonomy(self):
        """Loads the taxonomy JSON and builds the NetworkX Directed Graph."""
        if not os.path.exists(self.taxonomy_path):
            # Instead of failing, start with an empty graph if file doesn't exist
            # since we are moving to dynamic graphs in Phase 2
            return
            
        with open(self.taxonomy_path, "r") as f:
            data = json.load(f)
            
        for skill in data.get("skills", []):
            self.graph.add_node(skill["id"], **skill)
            
        for edge in data.get("edges", []):
            self.graph.add_edge(edge["source"], edge["target"])

    def load_dynamic_graph(self, nodes: List[Any], edges: List[Any]):
        """Loads a dynamically generated graph from LLM output, replacing the current graph."""
        self.graph.clear()
        
        for node in nodes:
            # node could be a dict or a Pydantic model (DynamicNode)
            node_dict = node if isinstance(node, dict) else node.model_dump()
            self.graph.add_node(node_dict["id"], **node_dict)
            
        for edge in edges:
            edge_dict = edge if isinstance(edge, dict) else edge.model_dump()
            # Ensure the source and target exist before adding the edge
            if edge_dict["source"] in self.graph and edge_dict["target"] in self.graph:
                self.graph.add_edge(edge_dict["source"], edge_dict["target"])

        self.last_cycle_report = {
            "had_cycles": False,
            "sccs_detected": 0,
            "removed_edges": [],
            "tier1_rounds": 0,
            "tier2_pruned_count": 0,
            "is_acyclic": nx.is_directed_acyclic_graph(self.graph),
        }

    def get_cyclic_components(self) -> List[List[str]]:
        """
        Detects cyclic components using Tarjan's Strongly Connected Components (SCC)
        algorithm, including non-trivial SCCs (|C| > 1) and explicit self-loops.
        """
        components: List[List[str]] = []
        for scc in nx.strongly_connected_components(self.graph):
            if len(scc) > 1:
                components.append(sorted(scc))
            elif len(scc) == 1:
                node = next(iter(scc))
                if self.graph.has_edge(node, node):
                    components.append([node])
        return components

    def get_cyclic_edges(self) -> List[Tuple[str, str]]:
        """Returns all directed edges participating in any cyclic SCC or self-loop."""
        cyclic_edges: List[Tuple[str, str]] = []
        for comp in self.get_cyclic_components():
            comp_set = set(comp)
            for u, v in self.graph.edges():
                if u in comp_set and v in comp_set:
                    cyclic_edges.append((u, v))
        return cyclic_edges

    @classmethod
    def _get_embedding_fn(cls):
        """Lazily initializes Chroma's local ONNX sentence-transformer embedder."""
        if cls._embedding_fn is None:
            try:
                from chromadb.utils import embedding_functions
                cls._embedding_fn = embedding_functions.DefaultEmbeddingFunction()
            except Exception:
                cls._embedding_fn = False
        return cls._embedding_fn if cls._embedding_fn is not False else None

    def _node_text(self, node_id: str) -> str:
        attrs = self.graph.nodes.get(node_id, {})
        name = attrs.get("name") or node_id.replace("_", " ")
        desc = attrs.get("description") or ""
        return f"{name}. {desc}".strip()

    def _compute_embedding_map(self, node_ids: List[str]) -> Dict[str, List[float]]:
        """Embeds nodes within a cyclic SCC once per resolution pass."""
        ef = self._get_embedding_fn()
        if ef is None or not node_ids:
            return {}
        try:
            texts = [self._node_text(nid) for nid in node_ids]
            vectors = ef(texts)
            return {nid: list(vec) for nid, vec in zip(node_ids, vectors)}
        except Exception:
            return {}

    @staticmethod
    def _cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
        dot = sum(a * b for a, b in zip(vec_a, vec_b))
        norm_a = math.sqrt(sum(a * a for a in vec_a))
        norm_b = math.sqrt(sum(b * b for b in vec_b))
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        return max(0.0, min(1.0, (dot / (norm_a * norm_b) + 1.0) / 2.0))

    def _lexical_similarity(self, u: str, v: str) -> float:
        tokens_u = set(self._node_text(u).lower().split())
        tokens_v = set(self._node_text(v).lower().split())
        if not tokens_u or not tokens_v:
            return 0.0
        return len(tokens_u & tokens_v) / len(tokens_u | tokens_v)

    def _directional_prior(self, u: str, v: str) -> float:
        """Scores likelihood that u precedes v based on foundational/advanced cues."""
        text_u = f"{u} {self._node_text(u)}".lower()
        text_v = f"{v} {self._node_text(v)}".lower()
        u_found = sum(1 for kw in _FOUNDATIONAL_CUES if kw in text_u)
        v_found = sum(1 for kw in _FOUNDATIONAL_CUES if kw in text_v)
        u_adv = sum(1 for kw in _ADVANCED_CUES if kw in text_u)
        v_adv = sum(1 for kw in _ADVANCED_CUES if kw in text_v)
        delta = (u_found - v_found) + (v_adv - u_adv)
        return max(0.0, min(1.0, 0.5 + 0.2 * delta))

    def _score_edge_for_retention(
        self,
        u: str,
        v: str,
        scc_subgraph: nx.DiGraph,
        embeddings: Dict[str, List[float]],
        similarity_fn: Optional[Callable[[str, str], float]] = None,
    ) -> float:
        """
        Scores edge (u -> v) inside a cyclic SCC using semantic relatedness and
        the Eades-Lin-Smyth Feedback Arc Set (FAS) vertex degree flow heuristic.
        Lower scores indicate weak or inverted prerequisite edges to prune first.
        """
        if similarity_fn is not None:
            sim_score = similarity_fn(u, v)
        elif u in embeddings and v in embeddings:
            sim_score = self._cosine_similarity(embeddings[u], embeddings[v])
        else:
            sim_score = self._lexical_similarity(u, v)

        # Eades-Lin-Smyth degree flow: foundational nodes have higher (out - in)
        flow_u = scc_subgraph.out_degree(u) - scc_subgraph.in_degree(u)
        flow_v = scc_subgraph.out_degree(v) - scc_subgraph.in_degree(v)
        flow_score = 1.0 / (1.0 + math.exp(-(flow_u - flow_v)))

        prior_score = self._directional_prior(u, v)
        return (0.45 * sim_score) + (0.35 * flow_score) + (0.20 * prior_score)

    def ensure_acyclic(
        self,
        similarity_fn: Optional[Callable[[str, str], float]] = None,
    ) -> bool:
        """
        Verifies that the graph is a Directed Acyclic Graph using Tarjan SCC isolation
        and deterministic Semantic + Eades-Lin-Smyth Feedback Arc Set (FAS) pruning.
        Returns True if cycles were removed, False if already acyclic.
        """
        if nx.is_directed_acyclic_graph(self.graph):
            self.last_cycle_report["is_acyclic"] = True
            return False

        removed_edges: List[Tuple[str, str]] = []
        initial_sccs = self.get_cyclic_components()

        # 1. Remove any self-loops immediately
        for node in list(self.graph.nodes()):
            if self.graph.has_edge(node, node):
                self.graph.remove_edge(node, node)
                removed_edges.append((node, node))

        # 2. Iteratively prune weakest edge in each remaining non-trivial SCC
        embeddings: Dict[str, List[float]] = {}
        while not nx.is_directed_acyclic_graph(self.graph):
            sccs = self.get_cyclic_components()
            if not sccs:
                break
            comp = sccs[0]
            scc_sub = self.graph.subgraph(comp)
            if similarity_fn is None and not embeddings:
                all_cyclic_nodes = sorted({n for c in sccs for n in c})
                embeddings = self._compute_embedding_map(all_cyclic_nodes)

            candidate_edges = list(scc_sub.edges())
            if not candidate_edges:
                break

            edge_to_remove = min(
                candidate_edges,
                key=lambda edge: (
                    self._score_edge_for_retention(
                        edge[0], edge[1], scc_sub, embeddings, similarity_fn
                    ),
                    edge[0],
                    edge[1],
                ),
            )
            print(
                f"[GraphEngine] Cycle detected in SCC {comp}! "
                f"FAS pruning edge {edge_to_remove} to enforce DAG."
            )
            self.graph.remove_edge(*edge_to_remove)
            removed_edges.append(edge_to_remove)

        self.last_cycle_report.update({
            "had_cycles": True,
            "sccs_detected": max(self.last_cycle_report.get("sccs_detected", 0), len(initial_sccs)),
            "removed_edges": self.last_cycle_report.get("removed_edges", []) + removed_edges,
            "tier2_pruned_count": self.last_cycle_report.get("tier2_pruned_count", 0) + len(removed_edges),
            "is_acyclic": nx.is_directed_acyclic_graph(self.graph),
        })
        return len(removed_edges) > 0

    def verify_acyclic(self) -> bool:
        """Returns True if the graph is a Directed Acyclic Graph (no circular dependencies)."""
        return nx.is_directed_acyclic_graph(self.graph)

    def get_prerequisite_chain(self, target_skills: List[str], current_skills: List[str] = None) -> List[str]:
        """
        Gets all prerequisite skills required to learn the target skills, 
        excluding those the user already has.
        """
        if current_skills is None:
            current_skills = []
            
        required_skills = set(target_skills)
        
        for target in target_skills:
            if target in self.graph:
                # nx.ancestors returns all nodes that have a path to target
                ancestors = nx.ancestors(self.graph, target)
                required_skills.update(ancestors)
                
        # Remove skills the user already has
        needed_skills = required_skills - set(current_skills)
        return list(needed_skills)

    def topological_sort(self, skills_subset: List[str]) -> List[str]:
        """
        Sorts a subset of skills topologically. 
        Ensures foundational skills come before dependent skills.
        """
        subgraph = self.graph.subgraph(skills_subset)
        if not nx.is_directed_acyclic_graph(subgraph):
            raise ValueError("The subgraph contains cycles and cannot be topologically sorted.")
            
        return list(nx.topological_sort(subgraph))

    def calculate_node_coordinates(self, skills_ordered: List[str]) -> Dict[str, Dict[str, float]]:
        """
        Calculates simple (x, y) coordinates for React Flow rendering.
        Basic algorithm: Assigns X based on topological generation/layer, Y based on spacing.
        """
        coordinates = {}
        subgraph = self.graph.subgraph(skills_ordered)
        
        # Calculate topological generations (layers)
        try:
            generations = list(nx.topological_generations(subgraph))
        except nx.NetworkXUnfeasible:
             # Fallback if there are cycles (shouldn't happen with our checks)
             generations = [skills_ordered]

        x_spacing = 420
        y_spacing = 180
        
        for x_idx, generation in enumerate(generations):
            for y_idx, node_id in enumerate(generation):
                coordinates[node_id] = {
                    "x": x_idx * x_spacing,
                    # Center the Y axis slightly depending on how many nodes are in this generation
                    "y": (y_idx - len(generation)/2.0) * y_spacing
                }
                
        return coordinates
