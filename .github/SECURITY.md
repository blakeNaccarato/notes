# Security Policy

## Supported Versions

We only support the latest version, but we try to show `DeprecationWarning`s for awhile prior to breaking compatibility.

## About some NPM vulnerabilities

Since we only compile to user templates for Obsidian Templater, the actual runtime environment is in Obsidian itself. We frequently run `npm audit fix` to reduce noise and vulnerabilities in the development environment, but some cannot be fixed without us having to maintain a newer NPM mirror of `obsidian-dataview` newer than `0.5.68` as is already mirrored on NPM (though outdated).

- [KaTeX (GHSA-238p-pmpm-9mq7)](https://github.com/advisories/GHSA-238p-pmpm-9mq7)
- [moment (GHSA-4p3w-j4w9-5jqw)](https://github.com/advisories/GHSA-4p3w-j4w9-5jqw)

## Reporting a Vulnerability

If you think you have found a vulnerability, please use [GitHub's security advisory form](<https://github.com/blakeNaccarato/notes/security/advisories/new>) or email Blake Naccarato at <blake.naccarato@gmail.com>.
