---
title: Environment Setup
layout: single
lang: en
locale: en-US
language_name: English
translation_key: ax3l-env-setup
---

- [OS Setup]({{ '/pages/os-setup/' | relative_url }})
- [Shared LlamaSrv setup](https://llamasrv.osoyalce.com/pages/environment-setup.html)
- [Ax3l installation and configuration]({{ '/pages/scripts/' | relative_url }})

Provision LlamaSrv independently with the model and its vision projector.
The current experiment uses Qwen 3.5 9B. The [first iteration]({{ '/ver3.x/' | relative_url }}) used 4B. Ax3l connects to its shared inference endpoint, normally port
`51001`; configure `llamasrv_url` in `/opt/prod/ax3l/conf/ax3l.json` when the service runs on another host. Ax3l itself needs no model files or GPU setup.

[Documentation index]({{ '/' | relative_url }})
