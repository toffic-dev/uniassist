# UniAssist frontend

React + TypeScript + Vite + Tailwind CSS. One app with two parts:

- `/` – the public chat application (`src/pages/Chat.tsx`)
- `/admin` – the administrator dashboard (`src/pages/admin/`)

```
npm install
npm run dev      # http://localhost:5173, forwards /api to the backend on :8000
npm run build    # production build in dist/
```

In production set `VITE_API_URL` to the backend URL (see `.env.example`).
