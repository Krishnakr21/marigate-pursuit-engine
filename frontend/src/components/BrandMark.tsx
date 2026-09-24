export function BrandMark({ className, posts }: { className: string; posts: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true">
      <path d="M6 28V5h5v23zM21 28V5h5v23z" className={posts} />
      <path d="M2 13h28v6H2z" className="fill-human" />
    </svg>
  );
}
