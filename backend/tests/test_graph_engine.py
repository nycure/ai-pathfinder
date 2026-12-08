import pytest
from services.graph_engine import SkillGraphEngine

@pytest.fixture
def graph_engine():
    return SkillGraphEngine()

def test_graph_loaded_correctly(graph_engine):
    assert len(graph_engine.graph.nodes) > 0
    assert len(graph_engine.graph.edges) > 0
    # Check if a known node exists
    assert "python_basics" in graph_engine.graph.nodes

def test_verify_acyclic(graph_engine):
    assert graph_engine.verify_acyclic() is True

def test_get_prerequisite_chain(graph_engine):
    # To learn deep_learning, one needs calculus and machine_learning_basics
    # To learn machine_learning_basics, one needs python_basics and linear_algebra
    required = graph_engine.get_prerequisite_chain(["deep_learning"])
    
    assert "calculus" in required
    assert "machine_learning_basics" in required
    assert "python_basics" in required
    assert "linear_algebra" in required
    assert "deep_learning" in required

def test_get_prerequisite_chain_with_current_skills(graph_engine):
    # User already knows python and linear algebra
    current = ["python_basics", "linear_algebra"]
    required = graph_engine.get_prerequisite_chain(["deep_learning"], current)
    
    assert "calculus" in required
    assert "machine_learning_basics" in required
    assert "deep_learning" in required
    
    # Should be excluded
    assert "python_basics" not in required
    assert "linear_algebra" not in required

def test_topological_sort(graph_engine):
    skills = ["deep_learning", "machine_learning_basics", "python_basics"]
    sorted_skills = graph_engine.topological_sort(skills)
    
    # python_basics must come before machine_learning_basics
    idx_python = sorted_skills.index("python_basics")
    idx_ml = sorted_skills.index("machine_learning_basics")
    idx_dl = sorted_skills.index("deep_learning")
    
    assert idx_python < idx_ml
    assert idx_ml < idx_dl

def test_calculate_node_coordinates(graph_engine):
    skills = ["python_basics", "machine_learning_basics", "deep_learning"]
    coords = graph_engine.calculate_node_coordinates(skills)
    
    assert "python_basics" in coords
    assert "x" in coords["python_basics"]
    assert "y" in coords["python_basics"]
    
    # python_basics (generation 0) should have smaller X than deep_learning (generation 2)
    assert coords["python_basics"]["x"] < coords["deep_learning"]["x"]


def test_tarjan_scc_and_fas_preserves_foundational_prerequisite():
    engine = SkillGraphEngine()
    nodes = [
        {"id": "python_basics", "name": "Python Basics Fundamentals", "description": "Core programming syntax"},
        {"id": "numpy_intro", "name": "NumPy Arrays", "description": "Numerical computing basics"},
        {"id": "advanced_pytorch", "name": "Advanced PyTorch Deployment", "description": "Production deep learning"},
    ]
    edges = [
        {"source": "python_basics", "target": "numpy_intro"},
        {"source": "python_basics", "target": "advanced_pytorch"},
        # Inverted hallucinated edge creating a 2-node cycle
        {"source": "advanced_pytorch", "target": "python_basics"},
    ]
    engine.load_dynamic_graph(nodes, edges)
    assert engine.verify_acyclic() is False
    assert engine.get_cyclic_components() == [["advanced_pytorch", "python_basics"]]

    changed = engine.ensure_acyclic(similarity_fn=lambda u, v: 0.75)
    assert changed is True
    assert engine.verify_acyclic() is True
    # Valid foundational direction must survive; inverted edge must be pruned
    assert engine.graph.has_edge("python_basics", "advanced_pytorch")
    assert not engine.graph.has_edge("advanced_pytorch", "python_basics")
    assert ("advanced_pytorch", "python_basics") in engine.last_cycle_report["removed_edges"]


def test_self_loop_removed_by_ensure_acyclic():
    engine = SkillGraphEngine()
    engine.load_dynamic_graph(
        [{"id": "docker", "name": "Docker", "description": "Containers"}],
        [{"source": "docker", "target": "docker"}],
    )
    assert engine.verify_acyclic() is False
    assert engine.ensure_acyclic(similarity_fn=lambda u, v: 0.5) is True
    assert engine.verify_acyclic() is True
    assert not engine.graph.has_edge("docker", "docker")
