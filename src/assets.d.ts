declare module '*.css';

declare module '*.md' {
  const url: string;
  export default url;
}

declare module '*.svg' {
  const url: string;
  export default url;
}

declare module '*.glb' {
  const url: string;
  export default url;
}
