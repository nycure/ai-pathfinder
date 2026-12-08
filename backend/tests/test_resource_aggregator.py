import pytest
from unittest.mock import MagicMock
from services.resource_aggregator import ResourceAggregator
from models.schemas import LearningResource, ResourceType

def test_resource_aggregator_official_doc_match():
    aggregator = ResourceAggregator()
    resources = aggregator.fetch_resources("Python", phase_level=1)
    assert len(resources) >= 1
    assert any("Python" in r.title for r in resources)
    assert any(r.type == ResourceType.DOCUMENTATION for r in resources)

def test_resource_aggregator_multi_tier():
    aggregator = ResourceAggregator()
    # Level 5 includes research paper + project + doc/video
    resources = aggregator.fetch_resources("Machine Learning", phase_level=5)
    assert len(resources) >= 2
    types = [r.type for r in resources]
    assert ResourceType.VIDEO in types or ResourceType.DOCUMENTATION in types

def test_resource_aggregator_arxiv_https_and_xml_parse():
    aggregator = ResourceAggregator()
    assert aggregator.client.follow_redirects is True

    sample_atom = b"""<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <title>Attention Is All You Need</title>
        <author><name>Ashish Vaswani</name></author>
        <link title="pdf" href="https://arxiv.org/pdf/1706.03762" />
      </entry>
    </feed>"""

    mock_client = MagicMock()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.content = sample_atom
    mock_client.get.return_value = mock_resp

    aggregator._get_client = lambda: mock_client
    paper = aggregator._fetch_live_arxiv_paper("Transformers")

    called_url = mock_client.get.call_args[0][0]
    assert called_url.startswith("https://export.arxiv.org/api/query?")
    assert paper.title == "Attention Is All You Need"
    assert paper.url == "https://arxiv.org/pdf/1706.03762"
