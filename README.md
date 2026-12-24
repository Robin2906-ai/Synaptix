This is a [Next.js](https://nextjs.org) project bootstrapped with [`create-next-app`](https://nextjs.org/docs/app/api-reference/cli/create-next-app).

## Getting Started

First, run the development server:

```bash
npm run dev
# or
yarn dev
# or
pnpm dev
# or
bun dev
```

Open [http://localhost:3000](http://localhost:3000) with your browser to see the result.

You can start editing the page by modifying `app/page.tsx`. The page auto-updates as you edit the file.

This project uses [`next/font`](https://nextjs.org/docs/app/building-your-application/optimizing/fonts) to automatically optimize and load [Geist](https://vercel.com/font), a new font family for Vercel.

## Learn More

To learn more about Next.js, take a look at the following resources:

- [Next.js Documentation](https://nextjs.org/docs) - learn about Next.js features and API.
- [Learn Next.js](https://nextjs.org/learn) - an interactive Next.js tutorial.

You can check out [the Next.js GitHub repository](https://github.com/vercel/next.js) - your feedback and contributions are welcome!

## Deploy on Vercel

The easiest way to deploy your Next.js app is to use the [Vercel Platform](https://vercel.com/new?utm_medium=default-template&filter=next.js&utm_source=create-next-app&utm_campaign=create-next-app-readme) from the creators of Next.js.

Check out our [Next.js deployment documentation](https://nextjs.org/docs/app/building-your-application/deploying) for more details.

## V5 Retrieval Improvements

Synaptix is an AI-powered technology intelligence platform.

- Intelligent local query routing
- Adaptive semantic retrieval
- Content cleaning and optimized chunking
- Local 384-dimensional MiniLM embeddings
- Context budgeting and deduplication
- GPT-6 Luna generation
- 79 passing automated tests in the V5 development run

The experimental V2 index reduced retrieved context
tokens by 57.48% in a ten-question benchmark.

See BENCHMARK.md for results and limitations.

## 24 December 2026 — feature branch

See [development handover](docs/DEVELOPMENT_HANDOVER_2026-12-24.md) for Synaptix-specific startup commands, evidence filtering, experimental routed/streamed chat, local-device read-aloud, news refresh controls, tests and release gates. The baseline chat stays the default. The optional refresh worker performs paid article analysis only when explicitly run with the apply flag.

