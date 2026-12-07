import { SITE_NAME } from "../config/site.js";
export function Brand({ href = "/" }) {
  return (
    <a className="brand nav__logo" href={href} aria-label={`${SITE_NAME} home`}>
      <span className="brand-symbol" aria-hidden="true">
        <span />
        <span />
        <span />
      </span>
      <span className="brand-name">{SITE_NAME.toLowerCase()}</span>
    </a>
  );
}
