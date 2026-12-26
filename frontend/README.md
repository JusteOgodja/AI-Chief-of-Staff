# AI Chief of Staff frontend

React 18, TypeScript, Vite and Tailwind CSS. The UI reads the local FastAPI
backend; unavailable requests display error/unavailable states rather than
invented organizational activity. There is no external deployment integration
or user authentication.

From the repository root, run the backend as described in the root README.
In a second terminal:

```sh
cd frontend
npm ci --ignore-scripts
npm run dev
```

Open http://localhost:8080. The Vite proxy forwards /api to the local backend.
Run `npm run typecheck`, `npm run lint`, `npm test` and `npm run build` before
submitting frontend changes. See the root README for setup and limitations.
