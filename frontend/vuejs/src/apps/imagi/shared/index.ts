/**
 * Code shared by the signed-in Imagi app — the builder and the project hub.
 *
 * They share a domain (a project) but nothing with the public site, so their
 * common code belongs here rather than in the site-wide `shared/`.
 */
export { useProjectFromSlug } from './composables/useProjectFromSlug'
