// The official WASHEEJ logo, cut from the brand sheet (tools/brand/make_logo_assets.py). Use it on light surfaces only;
// the wordmark already holds both scripts, so it is the same in Arabic and English. Always the sheet's own lockup:
// the mark above the wordmark (or the mark alone), never side by side.
export default function Logo({ size = 'md', markOnly = false }: { size?: 'sm' | 'md' | 'lg'; markOnly?: boolean }) {
  return (
    <span className={`brand brand-${size}`}>
      <img className="brand-mark" src="/brand/washeej-mark.png" alt={markOnly ? 'WASHEEJ | وشيج' : ''} width={260} height={224} />
      {!markOnly && <img className="brand-word" src="/brand/washeej-wordmark.png" alt="WASHEEJ | وشيج" width={683} height={100} />}
    </span>
  )
}
