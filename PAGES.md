# Hosting the demo on GitHub Pages

The simulator runs in one self-contained index.html, including shaders and numerical data. Its browser needs WebGL 2 and EXT_color_buffer_float. A visitor needs no solver service, API key or mission-data connection.

Keep development history and release files separate. When ready to publish, extract the Pages ZIP into the configured publishing folder of a dedicated demo repository or into a relativity subfolder of an existing Pages site. Keep index.html and the included .nojekyll marker together. If the site already uses Jekyll, keep its existing build configuration and include just the HTML as a static asset. The simulator has no root-relative asset URLs. A project repository named relativity normally uses https://OWNER.github.io/relativity/.

Review the HTML before publishing. The public file includes human-readable client code, generated GPU programs, numerical data and the VisiLang inputs, typed IR, SDK GLSL and adapted gallery shaders shown in the inspector. Publishing the parent repository would also expose unrelated history. No publishing action or licence grant is part of this candidate.

[GitHub Pages plans and paths](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages) cover free public sources and paid private sources. Treat a Pages site as public unless you configure eligible [private Pages access](https://docs.github.com/en/pages/getting-started-with-github-pages/changing-the-visibility-of-your-github-pages-site). Follow [Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits). A local test at /relativity/ checks static-path operation. It cannot verify account permissions, deployment configuration or a live github.io URL.
