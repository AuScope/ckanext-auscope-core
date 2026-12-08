/* global ckan */
(function () {
  'use strict';

  const doi = 'https://doi.org/';
  const handle = 'https://hdl.handle.net/';
  const rrid = 'https://scicrunch.org/resolver/';
  const archive = 'https://web.archive.org/';
  const invalidURL = /[\s\u0000-\u001f\u007f<>"\\]|%(?![0-9a-f]{2})/i;
  const aliases = [
    [doi, /^(?:https?:\/\/)?(?:(?:dx\.)?doi\.org\/|doi:)/i],
    [handle, /^(?:https?:\/\/)?(?:(?:hdl\.)?handle\.net\/|hdl:)/i],
    [rrid, /^(?:https?:\/\/)?scicrunch\.org\/resolver\//i],
    [archive, /^(?:https?:\/\/)?web\.archive\.org\//i]
  ];

  function website(value) {
    if (!/^https?:\/\/[^/]/i.test(value) || invalidURL.test(value)) return null;
    try {
      const url = new URL(value);
      return url.hostname && !url.username && !url.password && url.port !== '0' ? url : null;
    } catch (_) {
      return null;
    }
  }

  function resource(value, selected) {
    value = value.replace(/^(doi:|hdl:)\s+/i, '$1');
    if (!value || invalidURL.test(value)) return null;
    const alias = aliases.find(([, pattern]) => pattern.test(value));
    const path = alias ? value.replace(alias[1], '') : value;
    const allowed = [
      [doi, /^10\.\d+(?:\.\d+)*\/[^?#]+$/],
      [handle, /^\d+(?:\.\d+)*\/[^?#]+$/],
      [rrid, /^RRID:[a-z0-9]+_[a-z0-9_.:-]+$/i],
      [archive, /^web\/\d{14}\//i]
    ];
    const scheme = selected === 'https://dx.doi.org/' ? doi : selected;
    if (alias && scheme && alias[0] !== scheme) return null;
    const match = allowed.find(([resolver, pattern]) =>
      (!alias || alias[0] === resolver) && (!scheme || resolver === scheme) && pattern.test(path));
    if (!match) return null;
    if (match[0] === archive && !website(path.slice(19))) return null;
    const suffix = match[0] === rrid ? path.replace(/^rrid:/i, 'RRID:') : path;
    return {href: match[0] + suffix, scheme: match[0]};
  }

  function decoded(value) {
    // Decode valid octets individually if the identifier has a non-UTF-8 octet.
    try {
      return decodeURIComponent(value);
    } catch (_) {
      return value.replace(/%([0-9a-f]{2})/gi, (_, hex) => String.fromCharCode(parseInt(hex, 16)));
    }
  }

  function resourceKey(parsed) {
    if (!parsed) return '';
    const value = parsed.scheme === doi || parsed.scheme === handle ? decoded(parsed.href) : parsed.href;
    return parsed.scheme === doi ? value.toLowerCase() : value;
  }

  ckan.auscopePid = {doi, resource, resourceKey, website};
}());
