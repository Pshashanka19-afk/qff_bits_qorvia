/* Flat SVG characters (our own drawings) with CSS-driven poses.
   Poses: idle, look-user, look-phone, typing, smile-phone, worried  (Alice/Bob)
          idle, look-left, look-right, alarm                          (Eve)  */
window.Q = window.Q || {};
Q.characters = (function () {
  function svg(role) {
    let hairBack = "", hairFront = "", faceBase = '<circle class="skin" cx="100" cy="86" r="42"/>';
    if (role === "alice") {
      hairBack = '<path class="hair" d="M52 92 Q46 38 100 38 Q154 38 148 92 L152 142 Q130 132 128 112 L72 112 Q70 132 48 142 Z"/>';
      hairFront = '<path class="hair" d="M58 80 Q70 44 100 46 Q132 44 142 80 Q120 62 100 64 Q78 62 58 80Z"/>';
    } else if (role === "bob") {
      hairFront = '<path class="hair" d="M57 78 Q58 40 100 40 Q142 40 143 78 Q128 56 100 58 Q72 56 57 78Z"/>';
    } else {
      hairBack = '<path class="hood" d="M42 112 Q38 26 100 26 Q162 26 158 112 L160 156 Q100 142 40 156Z"/>';
      faceBase = '<ellipse class="face-dark" cx="100" cy="90" rx="36" ry="40"/>';
    }
    return (
      '<svg viewBox="0 0 200 250" aria-hidden="true">' +
      '<ellipse class="shadow" cx="100" cy="240" rx="62" ry="8"/>' +
      '<path class="body" d="M28 240 C28 168 62 150 100 150 C138 150 172 168 172 240 Z"/>' +
      '<rect class="skin" x="88" y="128" width="24" height="30" rx="8"/>' +
      '<g class="head">' + hairBack + faceBase + hairFront +
      '<g class="eyes"><ellipse class="eye-w" cx="84" cy="88" rx="9" ry="10"/><ellipse class="eye-w" cx="116" cy="88" rx="9" ry="10"/>' +
      '<circle class="pupil" cx="84" cy="88" r="4.2"/><circle class="pupil" cx="116" cy="88" r="4.2"/></g>' +
      '<path class="brow" d="M72 74 Q84 66 95 72"/><path class="brow" d="M105 72 Q116 66 128 74"/>' +
      '<ellipse class="cheek" cx="72" cy="104" rx="7" ry="4"/><ellipse class="cheek" cx="128" cy="104" rx="7" ry="4"/>' +
      '<path class="mouth m-flat" d="M90 112 L110 112"/>' +
      '<path class="mouth m-smile" d="M88 108 Q100 122 112 108"/>' +
      '<path class="mouth m-big" d="M84 106 Q100 130 116 106 Z" style="fill:#7a2e2e"/>' +
      '<path class="mouth m-worried" d="M90 118 Q100 107 110 118"/></g>' +
      '<path class="arm arm-down" d="M40 192 Q34 222 50 238"/><path class="arm arm-down" d="M160 192 Q166 222 150 238"/>' +
      '<g class="arm-up"><path class="arm" d="M44 178 Q52 214 82 214"/><path class="arm" d="M156 178 Q148 214 118 214"/></g>' +
      '<g class="thumbs"><circle class="thumb" cx="88" cy="212" r="6"/><circle class="thumb t2" cx="112" cy="212" r="6"/></g>' +
      '<g class="alarm"><circle cx="168" cy="38" r="18"/><text x="168" y="46">!</text></g>' +
      "</svg>"
    );
  }

  function mount(el, role) {
    el.className = "char " + role;
    el.dataset.role = role;
    el.innerHTML = svg(role) +
      '<div class="phone"><div class="pn"></div><div class="pt"></div></div>';
    setPhone(el, role === "bob" ? "Bob" : "Alice", "");
    setPose(el, "idle");
  }

  function setPose(el, pose) { el.dataset.pose = pose; }

  function setPhone(el, title, text, typing) {
    const pn = el.querySelector(".pn"), pt = el.querySelector(".pt");
    if (!pn || !pt) return;
    pn.textContent = title;
    pt.textContent = text || "";
    if (typing) {
      const c = document.createElement("span");
      c.className = "cur";
      pt.appendChild(c);
    }
  }

  return { mount: mount, setPose: setPose, setPhone: setPhone };
})();
