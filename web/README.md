# MKU Support Hub Web

Next.js frontend for the MKU AI support experience.

## Stack

- Next.js 16
- React 19
- Tailwind CSS
- shadcn-style UI primitives

## Environment

Create a `web/.env.local` file with:

```bash
BACKEND_API_URL=http://127.0.0.1:8000
BACKEND_API_KEY=your-api-key-here
```

The browser talks to `/api/chat`, and the route handler proxies requests to the FastAPI backend.

## Run

```bash
cd web
npm install
npm run dev
```

If the backend is running on a different host or port, update `BACKEND_API_URL` accordingly.
