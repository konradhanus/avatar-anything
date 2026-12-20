<div align="center">

<a href="https://konradhanus.github.io/avatar-anything/">
  <img src="../../assets/brand/banner.png" alt="Avatar Anything — 100% लोकल AI 3D कैरेक्टर पाइपलाइन" width="900" />
</a>

<p>
  <strong>एक सिंगल टेक्स्ट प्रॉम्प्ट से गेम-रेडी, 2K PBR टेक्सचर्ड, रिग्ड और एनिमेटेड 3D कैरेक्टर बनाएं — 100% आपके अपने लोकल GPU पर।</strong><br />
  <em>10-स्टेज ऑर्केस्ट्रेशन फ्लो · Dual-GPU पैरेललिज़्म · WebGL स्टूडियो · Blender 4.2 राउंडट्रिप · नेटिव MCP सर्वर (16 टूल्स)</em>
</p>

<p>
  <sub>
    <a href="../../README.md">English</a> ·
    <a href="README.zh-CN.md">简体中文</a> ·
    <a href="README.pl.md">Polski</a> ·
    <a href="README.de.md">Deutsch</a> ·
    <a href="README.fr.md">Français</a> ·
    <a href="README.pt-BR.md">Português</a> ·
    <strong>हिन्दी</strong>
  </sub>
</p>

</div>

---

## वास्तविक लोकल आउटपुट (Real Local Results)

<table>
  <tr>
    <td width="50%" align="center">
      <img src="../../assets/showcase/pipeline-stages.gif" alt="10-स्टेज कैरेक्टर पाइपलाइन" width="100%" /><br />
      <sub><strong>10-स्टेज विकास</strong> — कॉन्सेप्ट आर्ट → टर्नअराउंड → कोर्स 3D → 1536 स्कल्प्ट → वाटरटाइट → फेस रेटोपो → 2K PBR → रिग → मोशन → GLB/FBX</sub>
    </td>
    <td width="50%" align="center">
      <img src="../../assets/showcase/knight-animation.gif" alt="लाइव 3D एनिमेटेड नाइट" width="100%" /><br />
      <sub><strong>स्टेज 09 गेम-रेडी एक्सपोर्ट</strong> — 19,980 ट्राइएंगल्स · 65 बोंस · 2K PBR + नॉर्मल मैप · 12 स्केलेटल एनिमेशन</sub>
    </td>
  </tr>
</table>

<p align="center">
  <img src="../../assets/showcase/pipeline-stages-grid.png" alt="सभी 10 स्टेज एक साथ" width="900" />
</p>

---

## मुख्य विशेषताएं

- **केवल फ्लो आर्किटेक्चर (कॉपीराइट सुरक्षित):** इस रिपॉजिटरी में केवल मूल ऑर्केस्ट्रेशन कोड, वेब स्टूडियो UI, MCP सर्वर, Blender स्क्रिप्ट्स और इंस्टॉलर (**Apache-2.0**) शामिल हैं। सभी बाहरी टूल्स (`ComfyUI`, कस्टम नोड्स, `Blender`) और AI मॉडल वेट्स उपयोगकर्ता द्वारा उनके अपने लाइसेंस के तहत **अलग से डाउनलोड** किए जाते हैं।
- **स्मार्ट GPU हार्डवेयर सेलेक्टर (8 GB से 48 GB+ VRAM):** इंस्टॉलेशन के समय आपका GPU स्वतः पहचानता है (या मैनुअल विकल्प देता है) और अपने-आप सही क्वांटाइज़ेशन व VRAM सेटिंग्स लागू करता है।
- **लाइसेंस ट्रैक चयन:** डाउनलोड से पहले **Commercial-Safe ट्रैक** (केवल Apache-2.0 / MIT मॉडल) या **Research ट्रैक** चुनें।
- **नेटिव MCP सर्वर (16 टूल्स):** Claude Code, Cursor, Antigravity या Codex को `http://127.0.0.1:8765/mcp` से जोड़ें और AI एजेंट के साथ लाइव 3D कैरेक्टर बनाएं।

---

## वन-कमांड इंस्टॉलेशन

**Windows (PowerShell):**
```powershell
irm https://raw.githubusercontent.com/konradhanus/avatar-anything/main/install.ps1 | iex
```

**Linux / macOS (Bash):**
```bash
curl -fsSL https://raw.githubusercontent.com/konradhanus/avatar-anything/main/install.sh | bash
```

---

## लाइसेंस और स्पॉन्सर सहायता

- **Avatar Anything फ्लो लाइसेंस:** [Apache-2.0](../../LICENSE)
- **थर्ड-पार्टी लाइसेंस ऑडिट:** [THIRD_PARTY_LICENSES.md](../../THIRD_PARTY_LICENSES.md)
- **सपोर्ट और स्पॉन्सर (Stripe / Buy Me a Coffee / GitHub Sponsors):** [आधिकारिक वेबसाइट](https://konradhanus.github.io/avatar-anything/#support) · [SPONSORS.md](../../SPONSORS.md)
