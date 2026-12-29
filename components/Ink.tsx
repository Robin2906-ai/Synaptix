const paths = {
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0ZM15 15l6 6",
  home: "m3 10 9-7 9 7v11h-6v-7H9v7H3Z",
  explore: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0Zm-5.8-4.2-2.5 5.9-5.9 2.5 2.5-5.9Z",
  company: "M3 21V4h11v17m0-12h7v12H3M7 8h3m-3 4h3m-3 4h3",
  heart: "M12 21S2 15 2 8.5a5.5 5.5 0 0 1 10-3 5.5 5.5 0 0 1 10 3C22 15 12 21 12 21Z",
  ai: "M10 4c.9 6.5 2.4 8.1 8 9-5.6.9-7.1 2.5-8 9-.9-6.5-2.4-8.1-8-9 5.6-.9 7.1-2.5 8-9ZM19 1v6m-3-3h6",
  refresh: "M20 5v5h-5M4 19v-5h5m-5 0c1.8 7.5 11 8.6 15 3M5 7c4-5.6 13.2-4.5 15 3",
  right: "m9 5 7 7-7 7", left: "m15 5-7 7 7 7", up: "M12 21V4M5 11l7-7 7 7",
  open: "M5 19 19 5M6 5h13v13", arrow: "M3 12h17m-7-7 7 7-7 7",
  sun: "M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0ZM12 1v2m0 18v2M1 12h2m18 0h2M4 4l1.5 1.5m13 13L20 20M20 4l-1.5 1.5m-13 13L4 20",
  moon: "M20.5 15.5a9.3 9.3 0 0 1-12-12 9.3 9.3 0 1 0 12 12Z",
  clock: "M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 0 1 19 0ZM12 6v6l4 2",
  close: "M6 6l12 12M6 18 18 6",
  share: "M12 15V3M7.5 7.5 12 3l4.5 4.5M6 11H4v10h16V11h-2",
  video: "M3 5h18v14H3ZM10 9v6l5-3Z",
  layers: "m2 7 10-5 10 5-10 5Zm0 5 10 5 10-5M2 17l10 5 10-5",
};

export default function Ink({ name, size = 18 }: { name: keyof typeof paths; size?: number }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={paths[name]} /></svg>;
}

export function Logomark() {
  return <svg aria-hidden="true" width="36" height="36" viewBox="0 0 40 40">
    <g fill="currentColor" transform="skewX(-11) translate(4 0)">
      <path d="M37 3H14C8 3 4 7 4 13h22C32 13 36 9 37 3Z"/>
      <path d="M4 15h22c6 0 10 4 10 10H14C8 25 4 21 4 15Z"/>
      <path d="M3 37h23c6 0 10-4 10-10H14C8 27 4 31 3 37Z"/>
    </g>
  </svg>;
}
