import http from 'node:http';

export const MOCK_USER = {
  id: '00000000-0000-0000-0000-000000000001',
  aud: 'authenticated',
  role: 'authenticated',
  email: 'nitin@galgotias.edu',
  email_confirmed_at: '2026-10-01T00:00:00Z',
  phone: '',
  confirmed_at: '2026-10-01T00:00:00Z',
  last_sign_in_at: '2026-12-01T00:00:00Z',
  app_metadata: { provider: 'email', providers: ['email'] },
  user_metadata: { username: 'nitin_dev' },
  identities: [],
  created_at: '2026-10-01T00:00:00Z',
  updated_at: '2026-12-01T00:00:00Z',
};

// Minimal syntactically valid JWT payload so client libraries inspecting exp/sub succeed
const headerB64 = Buffer.from(JSON.stringify({ alg: 'HS256', typ: 'JWT' })).toString('base64url');
const payloadB64 = Buffer.from(
  JSON.stringify({
    sub: MOCK_USER.id,
    email: MOCK_USER.email,
    role: 'authenticated',
    aud: 'authenticated',
    exp: Math.floor(Date.now() / 1000) + 86400,
  }),
).toString('base64url');
export const MOCK_ACCESS_TOKEN = `${headerB64}.${payloadB64}.e2e-mock-signature`;

export const SAMPLE_ROADMAP_PAYLOAD = {
  profile: {
    target_role: 'Applied AI Engineer',
    skills: { Python: 'intermediate', SQL: 'beginner' },
    weekly_hours: 12,
    learning_pace: 'medium',
  },
  roadmap: {
    roadmap_id: 'rm-e2e-ai-eng',
    title: 'Applied AI Engineering Mastery Path',
    target_role: 'Applied AI Engineer',
    total_estimated_weeks: 12,
    total_hours: 144,
    learner_summary:
      'Tailored for an intermediate Python learner targeting LLM systems and production ML APIs (12 hrs/week).',
    skill_gap_summary: [
      'Linear Algebra & PyTorch Tensors',
      'Transformer Attention Mechanics',
      'RAG & Vector Indexing (ChromaDB)',
      'FastAPI Serving & Evaluation',
    ],
    nodes: [
      {
        id: 'python_foundations',
        type: 'customMilestoneNode',
        position: { x: 0, y: -90 },
        data: {
          label: 'Python Type Systems & Async I/O',
          phase: 1,
          phase_title: 'Foundations',
          description: 'Master async coroutines, type annotations, and Pydantic v2 validation.',
          status: 'completed',
          primary_resource: {
            id: 'res_py',
            title: 'Official Python 3 Documentation',
            provider: 'Python Software Foundation',
            url: 'https://docs.python.org/3/',
            type: 'documentation',
            estimated_hours: 6,
            cost: 'free',
            rating: 4.9,
            skills_covered: ['Python', 'AsyncIO', 'Pydantic'],
          },
          alternative_resources: [],
          why_recommended:
            'Builds concurrency fluency required before orchestrating multi-agent LLM calls.',
          skills_acquired: ['AsyncIO', 'Pydantic v2', 'Type Hints'],
          estimated_weeks: 2,
          difficulty: 'beginner',
        },
      },
      {
        id: 'pytorch_tensors',
        type: 'customMilestoneNode',
        position: { x: 0, y: 90 },
        data: {
          label: 'PyTorch Tensors & Autograd',
          phase: 1,
          phase_title: 'Foundations',
          description: 'Understand tensor broadcasting, automatic differentiation, and training loops.',
          status: 'completed',
          primary_resource: {
            id: 'res_pt',
            title: 'PyTorch Deep Learning Tutorials',
            provider: 'PyTorch Foundation',
            url: 'https://pytorch.org/tutorials/',
            type: 'documentation',
            estimated_hours: 10,
            cost: 'free',
            rating: 4.9,
            skills_covered: ['PyTorch', 'Autograd', 'Matrices'],
          },
          alternative_resources: [],
          why_recommended:
            'Establishes core deep learning intuition before fine-tuning transformer architectures.',
          skills_acquired: ['PyTorch', 'Autograd', 'CUDA Basics'],
          estimated_weeks: 2,
          difficulty: 'intermediate',
        },
      },
      {
        id: 'transformers_rag',
        type: 'customMilestoneNode',
        position: { x: 420, y: 0 },
        data: {
          label: 'Transformers & Semantic RAG Pipelines',
          phase: 2,
          phase_title: 'Core AI Systems',
          description:
            'Design self-attention workflows, dense embeddings (MiniLM), and ChromaDB hybrid retrieval.',
          status: 'available',
          primary_resource: {
            id: 'res_hf',
            title: 'Hugging Face Transformers Documentation',
            provider: 'Hugging Face',
            url: 'https://huggingface.co/docs/transformers',
            type: 'documentation',
            estimated_hours: 12,
            cost: 'free',
            rating: 4.9,
            skills_covered: ['Transformers', 'Embeddings', 'ChromaDB'],
          },
          alternative_resources: [
            {
              id: 'res_hf_gh',
              title: 'huggingface/transformers - State-of-the-art ML for PyTorch',
              provider: 'GitHub (142,000 ★)',
              url: 'https://github.com/huggingface/transformers',
              type: 'project',
              estimated_hours: 8,
              cost: 'free',
              rating: 4.9,
              skills_covered: ['Transformers', 'PyTorch'],
            },
          ],
          why_recommended:
            'Connects your Python and PyTorch foundations to retrieval-grounded generative architectures.',
          skills_acquired: ['Self-Attention', 'Dense Embeddings', 'ChromaDB'],
          estimated_weeks: 3,
          difficulty: 'intermediate',
        },
      },
      {
        id: 'multi_agent_fas',
        type: 'customMilestoneNode',
        position: { x: 840, y: -90 },
        data: {
          label: 'Deterministic Multi-Agent Orchestration',
          phase: 3,
          phase_title: 'Production Systems',
          description:
            'Implement schema-guided tool calling, Tarjan cycle checks, and thread-safe caching.',
          status: 'locked',
          primary_resource: null,
          alternative_resources: [],
          why_recommended:
            'Unlocks after mastering RAG grounding to prevent unconstrained agent hallucinations.',
          skills_acquired: ['FastAPI', 'DAG Verification', 'SSE Streaming'],
          estimated_weeks: 3,
          difficulty: 'advanced',
        },
      },
      {
        id: 'capstone_deploy',
        type: 'customMilestoneNode',
        position: { x: 840, y: 90 },
        data: {
          label: 'LLM Evaluation & GitHub Capstone',
          phase: 3,
          phase_title: 'Production Systems',
          description:
            'Ship a benchmarked AI application verified via automated test suites and GitHub CI.',
          status: 'locked',
          primary_resource: null,
          alternative_resources: [],
          why_recommended:
            'Synthesizes all upstream components into a verified public proof-of-work portfolio.',
          skills_acquired: ['Pytest', 'Benchmarking', 'CI/CD'],
          estimated_weeks: 2,
          difficulty: 'advanced',
        },
      },
    ],
    edges: [
      { id: 'e1', source: 'python_foundations', target: 'transformers_rag' },
      { id: 'e2', source: 'pytorch_tensors', target: 'transformers_rag' },
      { id: 'e3', source: 'transformers_rag', target: 'multi_agent_fas' },
      { id: 'e4', source: 'transformers_rag', target: 'capstone_deploy' },
    ],
  },
};

export function createMockServer() {
  return http.createServer((req, res) => {
    const origin = req.headers.origin || 'http://127.0.0.1:3100';
    res.setHeader('Access-Control-Allow-Origin', origin);
    res.setHeader('Access-Control-Allow-Credentials', 'true');
    res.setHeader('Access-Control-Allow-Headers', '*');
    res.setHeader('Access-Control-Allow-Methods', 'GET,POST,PUT,DELETE,OPTIONS');

    if (req.method === 'OPTIONS') {
      res.writeHead(204);
      res.end();
      return;
    }

    const url = new URL(req.url || '/', 'http://127.0.0.1:54321');
    const path = url.pathname;

    const sendJson = (status, body) => {
      res.writeHead(status, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify(body));
    };

    if (path === '/auth/v1/token' && req.method === 'POST') {
      return sendJson(200, {
        access_token: MOCK_ACCESS_TOKEN,
        token_type: 'bearer',
        expires_in: 3600,
        expires_at: Math.floor(Date.now() / 1000) + 3600,
        refresh_token: 'e2e-refresh-token',
        user: MOCK_USER,
      });
    }

    if (path === '/auth/v1/user' && req.method === 'GET') {
      const auth = req.headers.authorization || '';
      if (auth.startsWith('Bearer ')) {
        return sendJson(200, MOCK_USER);
      }
      return sendJson(401, { message: 'Auth session missing!' });
    }

    if (path === '/auth/v1/logout' && req.method === 'POST') {
      res.writeHead(204);
      res.end();
      return;
    }

    if (path === '/api/active-roadmap' && req.method === 'GET') {
      return sendJson(404, { detail: 'No active roadmap found' });
    }

    if (path === '/api/generate-roadmap' && req.method === 'POST') {
      return sendJson(200, SAMPLE_ROADMAP_PAYLOAD);
    }

    if (path === '/api/cohort/me' && req.method === 'GET') {
      return sendJson(200, {
        topic: 'Applied AI Engineering',
        members: [
          { username: 'nitin_dev', progress: 40, is_me: true },
          { username: 'yashvardhan', progress: 60, is_me: false },
        ],
      });
    }

    if (path.startsWith('/api/public/roadmap/') && req.method === 'GET') {
      return sendJson(200, SAMPLE_ROADMAP_PAYLOAD);
    }

    return sendJson(404, { error: `Unhandled mock route: ${req.method} ${path}` });
  });
}
