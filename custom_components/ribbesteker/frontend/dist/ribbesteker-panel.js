const we = globalThis, Oe = we.ShadowRoot && (we.ShadyCSS === void 0 || we.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, De = /* @__PURE__ */ Symbol(), Ie = /* @__PURE__ */ new WeakMap();
let rt = class {
  constructor(e, s, i) {
    if (this._$cssResult$ = !0, i !== De) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
    this.cssText = e, this.t = s;
  }
  get styleSheet() {
    let e = this.o;
    const s = this.t;
    if (Oe && e === void 0) {
      const i = s !== void 0 && s.length === 1;
      i && (e = Ie.get(s)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), i && Ie.set(s, e));
    }
    return e;
  }
  toString() {
    return this.cssText;
  }
};
const vt = (t) => new rt(typeof t == "string" ? t : t + "", void 0, De), q = (t, ...e) => {
  const s = t.length === 1 ? t[0] : e.reduce((i, n, r) => i + ((a) => {
    if (a._$cssResult$ === !0) return a.cssText;
    if (typeof a == "number") return a;
    throw Error("Value passed to 'css' function must be a 'css' function result: " + a + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
  })(n) + t[r + 1], t[0]);
  return new rt(s, t, De);
}, gt = (t, e) => {
  if (Oe) t.adoptedStyleSheets = e.map((s) => s instanceof CSSStyleSheet ? s : s.styleSheet);
  else for (const s of e) {
    const i = document.createElement("style"), n = we.litNonce;
    n !== void 0 && i.setAttribute("nonce", n), i.textContent = s.cssText, t.appendChild(i);
  }
}, Be = Oe ? (t) => t : (t) => t instanceof CSSStyleSheet ? ((e) => {
  let s = "";
  for (const i of e.cssRules) s += i.cssText;
  return vt(s);
})(t) : t;
const { is: yt, defineProperty: xt, getOwnPropertyDescriptor: _t, getOwnPropertyNames: wt, getOwnPropertySymbols: kt, getPrototypeOf: At } = Object, Ee = globalThis, Fe = Ee.trustedTypes, St = Fe ? Fe.emptyScript : "", Et = Ee.reactiveElementPolyfillSupport, ue = (t, e) => t, Ae = { toAttribute(t, e) {
  switch (e) {
    case Boolean:
      t = t ? St : null;
      break;
    case Object:
    case Array:
      t = t == null ? t : JSON.stringify(t);
  }
  return t;
}, fromAttribute(t, e) {
  let s = t;
  switch (e) {
    case Boolean:
      s = t !== null;
      break;
    case Number:
      s = t === null ? null : Number(t);
      break;
    case Object:
    case Array:
      try {
        s = JSON.parse(t);
      } catch {
        s = null;
      }
  }
  return s;
} }, Re = (t, e) => !yt(t, e), We = { attribute: !0, type: String, converter: Ae, reflect: !1, useDefault: !1, hasChanged: Re };
Symbol.metadata ??= /* @__PURE__ */ Symbol("metadata"), Ee.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
let se = class extends HTMLElement {
  static addInitializer(e) {
    this._$Ei(), (this.l ??= []).push(e);
  }
  static get observedAttributes() {
    return this.finalize(), this._$Eh && [...this._$Eh.keys()];
  }
  static createProperty(e, s = We) {
    if (s.state && (s.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(e) && ((s = Object.create(s)).wrapped = !0), this.elementProperties.set(e, s), !s.noAccessor) {
      const i = /* @__PURE__ */ Symbol(), n = this.getPropertyDescriptor(e, i, s);
      n !== void 0 && xt(this.prototype, e, n);
    }
  }
  static getPropertyDescriptor(e, s, i) {
    const { get: n, set: r } = _t(this.prototype, e) ?? { get() {
      return this[s];
    }, set(a) {
      this[s] = a;
    } };
    return { get: n, set(a) {
      const d = n?.call(this);
      r?.call(this, a), this.requestUpdate(e, d, i);
    }, configurable: !0, enumerable: !0 };
  }
  static getPropertyOptions(e) {
    return this.elementProperties.get(e) ?? We;
  }
  static _$Ei() {
    if (this.hasOwnProperty(ue("elementProperties"))) return;
    const e = At(this);
    e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
  }
  static finalize() {
    if (this.hasOwnProperty(ue("finalized"))) return;
    if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(ue("properties"))) {
      const s = this.properties, i = [...wt(s), ...kt(s)];
      for (const n of i) this.createProperty(n, s[n]);
    }
    const e = this[Symbol.metadata];
    if (e !== null) {
      const s = litPropertyMetadata.get(e);
      if (s !== void 0) for (const [i, n] of s) this.elementProperties.set(i, n);
    }
    this._$Eh = /* @__PURE__ */ new Map();
    for (const [s, i] of this.elementProperties) {
      const n = this._$Eu(s, i);
      n !== void 0 && this._$Eh.set(n, s);
    }
    this.elementStyles = this.finalizeStyles(this.styles);
  }
  static finalizeStyles(e) {
    const s = [];
    if (Array.isArray(e)) {
      const i = new Set(e.flat(1 / 0).reverse());
      for (const n of i) s.unshift(Be(n));
    } else e !== void 0 && s.push(Be(e));
    return s;
  }
  static _$Eu(e, s) {
    const i = s.attribute;
    return i === !1 ? void 0 : typeof i == "string" ? i : typeof e == "string" ? e.toLowerCase() : void 0;
  }
  constructor() {
    super(), this._$Ep = void 0, this.isUpdatePending = !1, this.hasUpdated = !1, this._$Em = null, this._$Ev();
  }
  _$Ev() {
    this._$ES = new Promise((e) => this.enableUpdating = e), this._$AL = /* @__PURE__ */ new Map(), this._$E_(), this.requestUpdate(), this.constructor.l?.forEach((e) => e(this));
  }
  addController(e) {
    (this._$EO ??= /* @__PURE__ */ new Set()).add(e), this.renderRoot !== void 0 && this.isConnected && e.hostConnected?.();
  }
  removeController(e) {
    this._$EO?.delete(e);
  }
  _$E_() {
    const e = /* @__PURE__ */ new Map(), s = this.constructor.elementProperties;
    for (const i of s.keys()) this.hasOwnProperty(i) && (e.set(i, this[i]), delete this[i]);
    e.size > 0 && (this._$Ep = e);
  }
  createRenderRoot() {
    const e = this.shadowRoot ?? this.attachShadow(this.constructor.shadowRootOptions);
    return gt(e, this.constructor.elementStyles), e;
  }
  connectedCallback() {
    this.renderRoot ??= this.createRenderRoot(), this.enableUpdating(!0), this._$EO?.forEach((e) => e.hostConnected?.());
  }
  enableUpdating(e) {
  }
  disconnectedCallback() {
    this._$EO?.forEach((e) => e.hostDisconnected?.());
  }
  attributeChangedCallback(e, s, i) {
    this._$AK(e, i);
  }
  _$ET(e, s) {
    const i = this.constructor.elementProperties.get(e), n = this.constructor._$Eu(e, i);
    if (n !== void 0 && i.reflect === !0) {
      const r = (i.converter?.toAttribute !== void 0 ? i.converter : Ae).toAttribute(s, i.type);
      this._$Em = e, r == null ? this.removeAttribute(n) : this.setAttribute(n, r), this._$Em = null;
    }
  }
  _$AK(e, s) {
    const i = this.constructor, n = i._$Eh.get(e);
    if (n !== void 0 && this._$Em !== n) {
      const r = i.getPropertyOptions(n), a = typeof r.converter == "function" ? { fromAttribute: r.converter } : r.converter?.fromAttribute !== void 0 ? r.converter : Ae;
      this._$Em = n;
      const d = a.fromAttribute(s, r.type);
      this[n] = d ?? this._$Ej?.get(n) ?? d, this._$Em = null;
    }
  }
  requestUpdate(e, s, i, n = !1, r) {
    if (e !== void 0) {
      const a = this.constructor;
      if (n === !1 && (r = this[e]), i ??= a.getPropertyOptions(e), !((i.hasChanged ?? Re)(r, s) || i.useDefault && i.reflect && r === this._$Ej?.get(e) && !this.hasAttribute(a._$Eu(e, i)))) return;
      this.C(e, s, i);
    }
    this.isUpdatePending === !1 && (this._$ES = this._$EP());
  }
  C(e, s, { useDefault: i, reflect: n, wrapped: r }, a) {
    i && !(this._$Ej ??= /* @__PURE__ */ new Map()).has(e) && (this._$Ej.set(e, a ?? s ?? this[e]), r !== !0 || a !== void 0) || (this._$AL.has(e) || (this.hasUpdated || i || (s = void 0), this._$AL.set(e, s)), n === !0 && this._$Em !== e && (this._$Eq ??= /* @__PURE__ */ new Set()).add(e));
  }
  async _$EP() {
    this.isUpdatePending = !0;
    try {
      await this._$ES;
    } catch (s) {
      Promise.reject(s);
    }
    const e = this.scheduleUpdate();
    return e != null && await e, !this.isUpdatePending;
  }
  scheduleUpdate() {
    return this.performUpdate();
  }
  performUpdate() {
    if (!this.isUpdatePending) return;
    if (!this.hasUpdated) {
      if (this.renderRoot ??= this.createRenderRoot(), this._$Ep) {
        for (const [n, r] of this._$Ep) this[n] = r;
        this._$Ep = void 0;
      }
      const i = this.constructor.elementProperties;
      if (i.size > 0) for (const [n, r] of i) {
        const { wrapped: a } = r, d = this[n];
        a !== !0 || this._$AL.has(n) || d === void 0 || this.C(n, void 0, r, d);
      }
    }
    let e = !1;
    const s = this._$AL;
    try {
      e = this.shouldUpdate(s), e ? (this.willUpdate(s), this._$EO?.forEach((i) => i.hostUpdate?.()), this.update(s)) : this._$EM();
    } catch (i) {
      throw e = !1, this._$EM(), i;
    }
    e && this._$AE(s);
  }
  willUpdate(e) {
  }
  _$AE(e) {
    this._$EO?.forEach((s) => s.hostUpdated?.()), this.hasUpdated || (this.hasUpdated = !0, this.firstUpdated(e)), this.updated(e);
  }
  _$EM() {
    this._$AL = /* @__PURE__ */ new Map(), this.isUpdatePending = !1;
  }
  get updateComplete() {
    return this.getUpdateComplete();
  }
  getUpdateComplete() {
    return this._$ES;
  }
  shouldUpdate(e) {
    return !0;
  }
  update(e) {
    this._$Eq &&= this._$Eq.forEach((s) => this._$ET(s, this[s])), this._$EM();
  }
  updated(e) {
  }
  firstUpdated(e) {
  }
};
se.elementStyles = [], se.shadowRootOptions = { mode: "open" }, se[ue("elementProperties")] = /* @__PURE__ */ new Map(), se[ue("finalized")] = /* @__PURE__ */ new Map(), Et?.({ ReactiveElement: se }), (Ee.reactiveElementVersions ??= []).push("2.1.2");
const Le = globalThis, Ve = (t) => t, Se = Le.trustedTypes, Je = Se ? Se.createPolicy("lit-html", { createHTML: (t) => t }) : void 0, at = "$lit$", z = `lit$${Math.random().toFixed(9).slice(2)}$`, ot = "?" + z, Ct = `<${ot}>`, Z = document, fe = () => Z.createComment(""), be = (t) => t === null || typeof t != "object" && typeof t != "function", Me = Array.isArray, Tt = (t) => Me(t) || typeof t?.[Symbol.iterator] == "function", Te = `[ 	
\f\r]`, ce = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, Ke = /-->/g, Ze = />/g, J = RegExp(`>|${Te}(?:([^\\s"'>=/]+)(${Te}*=${Te}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`, "g"), qe = /'/g, Xe = /"/g, lt = /^(?:script|style|textarea|title)$/i, dt = (t) => (e, ...s) => ({ _$litType$: t, strings: e, values: s }), o = dt(1), D = dt(2), ne = /* @__PURE__ */ Symbol.for("lit-noChange"), l = /* @__PURE__ */ Symbol.for("lit-nothing"), Ye = /* @__PURE__ */ new WeakMap(), K = Z.createTreeWalker(Z, 129);
function ct(t, e) {
  if (!Me(t) || !t.hasOwnProperty("raw")) throw Error("invalid template strings array");
  return Je !== void 0 ? Je.createHTML(e) : e;
}
const Nt = (t, e) => {
  const s = t.length - 1, i = [];
  let n, r = e === 2 ? "<svg>" : e === 3 ? "<math>" : "", a = ce;
  for (let d = 0; d < s; d++) {
    const c = t[d];
    let u, f, m = -1, y = 0;
    for (; y < c.length && (a.lastIndex = y, f = a.exec(c), f !== null); ) y = a.lastIndex, a === ce ? f[1] === "!--" ? a = Ke : f[1] !== void 0 ? a = Ze : f[2] !== void 0 ? (lt.test(f[2]) && (n = RegExp("</" + f[2], "g")), a = J) : f[3] !== void 0 && (a = J) : a === J ? f[0] === ">" ? (a = n ?? ce, m = -1) : f[1] === void 0 ? m = -2 : (m = a.lastIndex - f[2].length, u = f[1], a = f[3] === void 0 ? J : f[3] === '"' ? Xe : qe) : a === Xe || a === qe ? a = J : a === Ke || a === Ze ? a = ce : (a = J, n = void 0);
    const _ = a === J && t[d + 1].startsWith("/>") ? " " : "";
    r += a === ce ? c + Ct : m >= 0 ? (i.push(u), c.slice(0, m) + at + c.slice(m) + z + _) : c + z + (m === -2 ? d : _);
  }
  return [ct(t, r + (t[s] || "<?>") + (e === 2 ? "</svg>" : e === 3 ? "</math>" : "")), i];
};
class $e {
  constructor({ strings: e, _$litType$: s }, i) {
    let n;
    this.parts = [];
    let r = 0, a = 0;
    const d = e.length - 1, c = this.parts, [u, f] = Nt(e, s);
    if (this.el = $e.createElement(u, i), K.currentNode = this.el.content, s === 2 || s === 3) {
      const m = this.el.content.firstChild;
      m.replaceWith(...m.childNodes);
    }
    for (; (n = K.nextNode()) !== null && c.length < d; ) {
      if (n.nodeType === 1) {
        if (n.hasAttributes()) for (const m of n.getAttributeNames()) if (m.endsWith(at)) {
          const y = f[a++], _ = n.getAttribute(m).split(z), k = /([.?@])?(.*)/.exec(y);
          c.push({ type: 1, index: r, name: k[2], strings: _, ctor: k[1] === "." ? Ot : k[1] === "?" ? Dt : k[1] === "@" ? Rt : Ce }), n.removeAttribute(m);
        } else m.startsWith(z) && (c.push({ type: 6, index: r }), n.removeAttribute(m));
        if (lt.test(n.tagName)) {
          const m = n.textContent.split(z), y = m.length - 1;
          if (y > 0) {
            n.textContent = Se ? Se.emptyScript : "";
            for (let _ = 0; _ < y; _++) n.append(m[_], fe()), K.nextNode(), c.push({ type: 2, index: ++r });
            n.append(m[y], fe());
          }
        }
      } else if (n.nodeType === 8) if (n.data === ot) c.push({ type: 2, index: r });
      else {
        let m = -1;
        for (; (m = n.data.indexOf(z, m + 1)) !== -1; ) c.push({ type: 7, index: r }), m += z.length - 1;
      }
      r++;
    }
  }
  static createElement(e, s) {
    const i = Z.createElement("template");
    return i.innerHTML = e, i;
  }
}
function re(t, e, s = t, i) {
  if (e === ne) return e;
  let n = i !== void 0 ? s._$Co?.[i] : s._$Cl;
  const r = be(e) ? void 0 : e._$litDirective$;
  return n?.constructor !== r && (n?._$AO?.(!1), r === void 0 ? n = void 0 : (n = new r(t), n._$AT(t, s, i)), i !== void 0 ? (s._$Co ??= [])[i] = n : s._$Cl = n), n !== void 0 && (e = re(t, n._$AS(t, e.values), n, i)), e;
}
class Pt {
  constructor(e, s) {
    this._$AV = [], this._$AN = void 0, this._$AD = e, this._$AM = s;
  }
  get parentNode() {
    return this._$AM.parentNode;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  u(e) {
    const { el: { content: s }, parts: i } = this._$AD, n = (e?.creationScope ?? Z).importNode(s, !0);
    K.currentNode = n;
    let r = K.nextNode(), a = 0, d = 0, c = i[0];
    for (; c !== void 0; ) {
      if (a === c.index) {
        let u;
        c.type === 2 ? u = new ve(r, r.nextSibling, this, e) : c.type === 1 ? u = new c.ctor(r, c.name, c.strings, this, e) : c.type === 6 && (u = new Lt(r, this, e)), this._$AV.push(u), c = i[++d];
      }
      a !== c?.index && (r = K.nextNode(), a++);
    }
    return K.currentNode = Z, n;
  }
  p(e) {
    let s = 0;
    for (const i of this._$AV) i !== void 0 && (i.strings !== void 0 ? (i._$AI(e, i, s), s += i.strings.length - 2) : i._$AI(e[s])), s++;
  }
}
class ve {
  get _$AU() {
    return this._$AM?._$AU ?? this._$Cv;
  }
  constructor(e, s, i, n) {
    this.type = 2, this._$AH = l, this._$AN = void 0, this._$AA = e, this._$AB = s, this._$AM = i, this.options = n, this._$Cv = n?.isConnected ?? !0;
  }
  get parentNode() {
    let e = this._$AA.parentNode;
    const s = this._$AM;
    return s !== void 0 && e?.nodeType === 11 && (e = s.parentNode), e;
  }
  get startNode() {
    return this._$AA;
  }
  get endNode() {
    return this._$AB;
  }
  _$AI(e, s = this) {
    e = re(this, e, s), be(e) ? e === l || e == null || e === "" ? (this._$AH !== l && this._$AR(), this._$AH = l) : e !== this._$AH && e !== ne && this._(e) : e._$litType$ !== void 0 ? this.$(e) : e.nodeType !== void 0 ? this.T(e) : Tt(e) ? this.k(e) : this._(e);
  }
  O(e) {
    return this._$AA.parentNode.insertBefore(e, this._$AB);
  }
  T(e) {
    this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
  }
  _(e) {
    this._$AH !== l && be(this._$AH) ? this._$AA.nextSibling.data = e : this.T(Z.createTextNode(e)), this._$AH = e;
  }
  $(e) {
    const { values: s, _$litType$: i } = e, n = typeof i == "number" ? this._$AC(e) : (i.el === void 0 && (i.el = $e.createElement(ct(i.h, i.h[0]), this.options)), i);
    if (this._$AH?._$AD === n) this._$AH.p(s);
    else {
      const r = new Pt(n, this), a = r.u(this.options);
      r.p(s), this.T(a), this._$AH = r;
    }
  }
  _$AC(e) {
    let s = Ye.get(e.strings);
    return s === void 0 && Ye.set(e.strings, s = new $e(e)), s;
  }
  k(e) {
    Me(this._$AH) || (this._$AH = [], this._$AR());
    const s = this._$AH;
    let i, n = 0;
    for (const r of e) n === s.length ? s.push(i = new ve(this.O(fe()), this.O(fe()), this, this.options)) : i = s[n], i._$AI(r), n++;
    n < s.length && (this._$AR(i && i._$AB.nextSibling, n), s.length = n);
  }
  _$AR(e = this._$AA.nextSibling, s) {
    for (this._$AP?.(!1, !0, s); e !== this._$AB; ) {
      const i = Ve(e).nextSibling;
      Ve(e).remove(), e = i;
    }
  }
  setConnected(e) {
    this._$AM === void 0 && (this._$Cv = e, this._$AP?.(e));
  }
}
class Ce {
  get tagName() {
    return this.element.tagName;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  constructor(e, s, i, n, r) {
    this.type = 1, this._$AH = l, this._$AN = void 0, this.element = e, this.name = s, this._$AM = n, this.options = r, i.length > 2 || i[0] !== "" || i[1] !== "" ? (this._$AH = Array(i.length - 1).fill(new String()), this.strings = i) : this._$AH = l;
  }
  _$AI(e, s = this, i, n) {
    const r = this.strings;
    let a = !1;
    if (r === void 0) e = re(this, e, s, 0), a = !be(e) || e !== this._$AH && e !== ne, a && (this._$AH = e);
    else {
      const d = e;
      let c, u;
      for (e = r[0], c = 0; c < r.length - 1; c++) u = re(this, d[i + c], s, c), u === ne && (u = this._$AH[c]), a ||= !be(u) || u !== this._$AH[c], u === l ? e = l : e !== l && (e += (u ?? "") + r[c + 1]), this._$AH[c] = u;
    }
    a && !n && this.j(e);
  }
  j(e) {
    e === l ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
  }
}
class Ot extends Ce {
  constructor() {
    super(...arguments), this.type = 3;
  }
  j(e) {
    this.element[this.name] = e === l ? void 0 : e;
  }
}
class Dt extends Ce {
  constructor() {
    super(...arguments), this.type = 4;
  }
  j(e) {
    this.element.toggleAttribute(this.name, !!e && e !== l);
  }
}
class Rt extends Ce {
  constructor(e, s, i, n, r) {
    super(e, s, i, n, r), this.type = 5;
  }
  _$AI(e, s = this) {
    if ((e = re(this, e, s, 0) ?? l) === ne) return;
    const i = this._$AH, n = e === l && i !== l || e.capture !== i.capture || e.once !== i.once || e.passive !== i.passive, r = e !== l && (i === l || n);
    n && this.element.removeEventListener(this.name, this, i), r && this.element.addEventListener(this.name, this, e), this._$AH = e;
  }
  handleEvent(e) {
    typeof this._$AH == "function" ? this._$AH.call(this.options?.host ?? this.element, e) : this._$AH.handleEvent(e);
  }
}
class Lt {
  constructor(e, s, i) {
    this.element = e, this.type = 6, this._$AN = void 0, this._$AM = s, this.options = i;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  _$AI(e) {
    re(this, e);
  }
}
const Mt = Le.litHtmlPolyfillSupport;
Mt?.($e, ve), (Le.litHtmlVersions ??= []).push("3.3.3");
const jt = (t, e, s) => {
  const i = s?.renderBefore ?? e;
  let n = i._$litPart$;
  if (n === void 0) {
    const r = s?.renderBefore ?? null;
    i._$litPart$ = n = new ve(e.insertBefore(fe(), r), r, void 0, s ?? {});
  }
  return n._$AI(t), n;
};
const je = globalThis;
class P extends se {
  constructor() {
    super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
  }
  createRenderRoot() {
    const e = super.createRenderRoot();
    return this.renderOptions.renderBefore ??= e.firstChild, e;
  }
  update(e) {
    const s = this.render();
    this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = jt(s, this.renderRoot, this.renderOptions);
  }
  connectedCallback() {
    super.connectedCallback(), this._$Do?.setConnected(!0);
  }
  disconnectedCallback() {
    super.disconnectedCallback(), this._$Do?.setConnected(!1);
  }
  render() {
    return ne;
  }
}
P._$litElement$ = !0, P.finalized = !0, je.litElementHydrateSupport?.({ LitElement: P });
const Ut = je.litElementPolyfillSupport;
Ut?.({ LitElement: P });
(je.litElementVersions ??= []).push("4.2.2");
const ae = (t) => (e, s) => {
  s !== void 0 ? s.addInitializer(() => {
    customElements.define(t, e);
  }) : customElements.define(t, e);
};
const Ht = { attribute: !0, type: String, converter: Ae, reflect: !1, hasChanged: Re }, zt = (t = Ht, e, s) => {
  const { kind: i, metadata: n } = s;
  let r = globalThis.litPropertyMetadata.get(n);
  if (r === void 0 && globalThis.litPropertyMetadata.set(n, r = /* @__PURE__ */ new Map()), i === "setter" && ((t = Object.create(t)).wrapped = !0), r.set(s.name, t), i === "accessor") {
    const { name: a } = s;
    return { set(d) {
      const c = e.get.call(this);
      e.set.call(this, d), this.requestUpdate(a, c, t, !0, d);
    }, init(d) {
      return d !== void 0 && this.C(a, void 0, t, d), d;
    } };
  }
  if (i === "setter") {
    const { name: a } = s;
    return function(d) {
      const c = this[a];
      e.call(this, d), this.requestUpdate(a, c, t, !0, d);
    };
  }
  throw Error("Unsupported decorator location: " + i);
};
function $(t) {
  return (e, s) => typeof s == "object" ? zt(t, e, s) : ((i, n, r) => {
    const a = n.hasOwnProperty(r);
    return n.constructor.createProperty(r, i), a ? Object.getOwnPropertyDescriptor(n, r) : void 0;
  })(t, e, s);
}
function b(t) {
  return $({ ...t, state: !0, attribute: !1 });
}
const U = "ribbesteker/recipes/", S = {
  list: (t) => t.callWS({ type: U + "list" }),
  get: (t, e) => t.callWS({ type: U + "get", recipe_id: e }),
  validate: (t, e) => t.callWS({ type: U + "validate", recipe: e }),
  save: (t, e) => t.callWS({ type: U + "save", recipe: e }),
  delete: (t, e) => t.callWS({ type: U + "delete", recipe_id: e }),
  import: (t, e, s) => t.callWS({ type: U + "import", recipe: e, on_conflict: s }),
  export: (t, e) => t.callWS({ type: U + "export", recipe_id: e }),
  simulate: (t, e, s) => t.callWS({ type: U + "simulate", recipe: e, ...s ? { estimate: s } : {} })
};
function R(t) {
  return t && typeof t == "object" && "message" in t ? String(t.message) : String(t);
}
const te = {
  subscribe: (t, e) => t.connection.subscribeMessage(e, { type: "ribbesteker/cook/subscribe" }),
  select: (t, e) => t.callWS({ type: "ribbesteker/cook/select", ...e }),
  ovenControl: (t, e) => t.callWS({ type: "ribbesteker/cook/oven_control", enabled: e }),
  service: (t, e, s = {}) => t.callService("ribbesteker", e, s)
}, Ge = {
  idle: "Ready for a cook",
  scheduled: "Scheduled",
  preparing: "Preparing",
  cooking: "Cooking",
  attention: "Your turn",
  problem: "Problem",
  resting: "Resting",
  done: "Done",
  aborted: "Aborted"
}, It = {
  probe_stale: "No reading from the core thermometer. Check the probe.",
  probe_implausible: "The core reading looks wrong. Is the probe touching bone, or out in the air?",
  core_behind: "The core is behind the recipe, so this step has been extended.",
  probe_moved: "The core temperature dropped suddenly. Is the probe back in the thickest part?",
  checkpoint_no_probe: "No core reading at the checkpoint; the plan uses your estimate.",
  core_low_at_exit: "The core is low for the end of this step.",
  deadline_passed: "Nobody confirmed in time, so the oven has been turned off.",
  core_target_not_reached: "The core did not reach its target in time.",
  oven_not_following: "The oven did not follow. Set it by hand, then press Oven set."
};
function Bt(t) {
  return It[t] ?? t.replaceAll("_", " ");
}
function Ft(t, e) {
  if (e.reset) return e.points.slice();
  if (!e.points.length) return t;
  const s = t.length ? t[t.length - 1][0] : -1 / 0;
  return t.concat(e.points.filter((i) => i[0] > s));
}
function Wt(t, e, s) {
  return Date.parse(t.now) + (s - e) * t.speed;
}
function Qe(t) {
  if (t <= 0) return "now";
  const e = Math.ceil(t / 6e4);
  if (e <= 1) return "under a minute";
  const s = Math.floor(e / 60), i = e % 60;
  return s && i ? `${s} h ${i} min` : s ? `${s} h` : `${i} min`;
}
function Vt(t, e, s) {
  if (t === null) return "—";
  const i = new Date(typeof t == "number" ? t : Date.parse(t)), n = i.toLocaleTimeString(s, { hour: "2-digit", minute: "2-digit" });
  return new Date(e).toDateString() === i.toDateString() ? n : `${i.toLocaleDateString(s, { weekday: "short" })} ${n}`;
}
function Jt(t) {
  const e = [];
  let s = null;
  for (const i of t)
    i.oven && (s = i.oven.mode === "off" ? null : i.oven.temp), i.end !== null && e.push([Date.parse(i.start) / 1e3, Date.parse(i.end) / 1e3, s]);
  return e;
}
function Kt(t, e, s) {
  const i = [
    ...t.timeline.map((d) => Date.parse(d.start) / 1e3),
    ...e.length ? [e[0][0]] : []
  ], n = [
    s,
    ...t.timeline.map((d) => d.end ? Date.parse(d.end) / 1e3 : s),
    ...e.length ? [e[e.length - 1][0]] : []
  ], r = i.length ? Math.min(...i) : s, a = Math.max(...n, r + 3600);
  return [r, a];
}
function Zt(t) {
  const e = t.timeline.findIndex((s) => s.status === "current");
  return e < 0 ? null : [e + 1, t.timeline.length];
}
function qt(t) {
  const e = t.trim().replace(",", ".").replace(/\s*°?\s*C?$/i, "");
  if (e === "") return null;
  const s = Number(e);
  return !Number.isFinite(s) || s < 0 || s > 120 ? null : s;
}
const Xt = {
  ok: "",
  no_reading: "no reading",
  implausible: "wrong reading",
  moved: "pulled out?",
  not_rising: "not in the meat?",
  ignored: "ignored by you"
};
function Yt(t) {
  const e = t.temperature === null ? "—" : `${t.temperature.toFixed(1)} °C`, s = t.status === "ok" ? t.used ? "in use" : "" : Xt[t.status];
  return `${t.name}: ${e}${s ? `, ${s}` : ""}`;
}
function Gt(t, e) {
  return t.status !== "ignored" && e.some((s) => s.entity !== t.entity && s.status !== "ignored");
}
function Qt(t) {
  const e = t.probe.probes.find((s) => s.used);
  return !e || e.temperature === null || t.core === null ? !1 : e.temperature - t.core > 0.2;
}
const es = "ribbesteker-recipe", ts = 1, et = 210;
function ge(t) {
  return JSON.parse(JSON.stringify(t));
}
function ss(t = "my_recipe") {
  return {
    format: es,
    schema_version: ts,
    id: t,
    name: "My recipe",
    language: "en",
    phases: [
      {
        id: "preheat",
        name: "Preheat",
        oven: { temp: 180, mode: "fan" },
        before_start: { lead_minutes: 15 },
        starts_cook: !0,
        end: "confirm",
        nominal_minutes: 15,
        deadline_minutes: 60,
        on_deadline: "oven_off",
        action: { text: "Put it in the oven and confirm.", needs_confirm: !0 }
      },
      { id: "cook", name: "Cook", oven: { temp: 180, mode: "fan" }, duration_minutes: 60 },
      {
        id: "rest",
        name: "Rest",
        oven: "off",
        duration_minutes: 10,
        action: { text: "Take it out and let it rest.", needs_confirm: !0 }
      }
    ]
  };
}
function ht(t) {
  return t.toLowerCase().normalize("NFKD").replace(/[̀-ͯ]/g, "").replace(/æ/g, "ae").replace(/ø/g, "o").replace(/å/g, "a").replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 64);
}
function me(t, e) {
  const s = new Set(e), i = ht(t) || "recipe";
  if (!s.has(i)) return i;
  for (let n = 2; ; n++) {
    const r = `_${n}`, a = i.slice(0, 64 - r.length) + r;
    if (!s.has(a)) return a;
  }
}
function pt(t, e) {
  const s = ge(t);
  return s.id = me(`${t.id}_copy`, e), s.name = `${t.name} (copy)`, s;
}
function tt(t) {
  const e = t.end ?? "time";
  return e === "confirm" ? "confirm" : typeof e == "object" ? "core" : "time";
}
function st(t, e) {
  const s = ge(t), i = s.duration_minutes ?? s.nominal_minutes ?? 60;
  if (delete s.duration_minutes, delete s.nominal_minutes, e !== "confirm" && (delete s.deadline_minutes, delete s.on_deadline), e === "time")
    delete s.end, s.duration_minutes = i;
  else if (e === "confirm")
    s.end = "confirm", s.nominal_minutes = i, s.oven !== "off" && (s.deadline_minutes ??= i * 4, s.on_deadline ??= "oven_off");
  else {
    const r = (typeof t.end == "object" ? t.end : void 0) ?? {
      core_at_least: 60,
      min_minutes: Math.max(1, Math.round(i / 2)),
      max_minutes: i * 2
    };
    s.end = r, s.nominal_minutes = i;
  }
  return s;
}
function is(t) {
  const e = t.oven ?? "keep";
  return e === "keep" || e === "off" ? e : "heat";
}
function ns(t, e) {
  const s = ge(t);
  if (e === "heat") {
    const i = s.oven;
    s.oven = typeof i == "object" ? i : { temp: 180, mode: "fan" };
  } else
    s.oven = e;
  return s;
}
function Ne(t) {
  return t.before_start !== void 0;
}
function rs(t) {
  return { id: me("phase", t), name: "New phase", oven: "keep", duration_minutes: 30 };
}
function as(t, e, s) {
  const i = e + s;
  if (e < 0 || e >= t.length || i < 0 || i >= t.length) return t;
  const n = t.slice();
  return [n[e], n[i]] = [n[i], n[e]], n;
}
function ut(t) {
  const e = [];
  for (const s of t.split(".")) {
    if (!s) continue;
    const i = /^([^[\]]*)((?:\[\d+\])*)$/.exec(s);
    if (!i) {
      e.push(s);
      continue;
    }
    i[1] && e.push(i[1]);
    for (const n of i[2].matchAll(/\[(\d+)\]/g)) e.push(Number(n[1]));
  }
  return e;
}
function N(t, e, s) {
  const i = ut(e), n = ge(t);
  let r = n;
  return i.forEach((a, d) => {
    if (d === i.length - 1) {
      (s === void 0 || s === "") && !Array.isArray(r) ? delete r[a] : r[a] = s;
      return;
    }
    (r[a] === null || typeof r[a] != "object") && (r[a] = typeof i[d + 1] == "number" ? [] : {}), r = r[a];
  }), n;
}
function Pe(t) {
  if (t.trim() === "") return;
  const e = Number(t.replace(",", "."));
  return Number.isFinite(e) ? e : void 0;
}
function ke(t, e) {
  return t.filter((s) => s.path === e);
}
function mt(t, e) {
  return t.filter(
    (s) => s.path === e || s.path.startsWith(e + ".") || s.path.startsWith(e + "[")
  );
}
function he(t) {
  return JSON.stringify(t, null, 2);
}
function ft(t) {
  try {
    const e = JSON.parse(t);
    return e === null || typeof e != "object" || Array.isArray(e) ? { error: "The JSON must be an object." } : { recipe: e };
  } catch (e) {
    return { error: e instanceof Error ? e.message : String(e) };
  }
}
function ie(t) {
  const e = Math.round(t), s = e < 0 ? "−" : "", i = Math.floor(Math.abs(e) / 60), n = Math.abs(e) % 60;
  return i && n ? `${s}${i} h ${n} min` : i ? `${s}${i} h` : `${s}${n} min`;
}
function _e(t) {
  const e = Math.round(t), s = e < 0 ? "−" : "", i = Math.abs(e);
  return `${s}${Math.floor(i / 60)}:${String(i % 60).padStart(2, "0")}`;
}
function it(t) {
  return t === void 0 || t === "keep" ? "keep" : t === "off" ? "off" : `${t.temp} °C ${t.mode === "fan" ? "fan" : "top and bottom"}`;
}
function os(t, e) {
  if (!t) return "Recipe";
  const s = ut(t), i = [];
  for (let n = 0; n < s.length; n++) {
    const r = s[n], a = s[n + 1];
    if ((r === "phases" || r === "estimates") && typeof a == "number") {
      const d = e[r]?.[a], c = d?.name || d?.label || d?.id;
      i.push(`${r === "phases" ? "Phase" : "Estimate"} ${a + 1}${c ? ` (${c})` : ""}`), n++;
    } else typeof r == "number" ? i.push(`row ${r + 1}`) : i.push(r.replaceAll("_", " "));
  }
  return i.join(" › ");
}
function nt(t) {
  const e = t.end ?? "time";
  return Ne(t) && e === "time" ? `${t.before_start.lead_minutes} min before start` : e === "confirm" ? "when confirmed" : typeof e == "object" ? `core ≥ ${e.core_at_least} °C` : t.duration_minutes !== void 0 ? ie(t.duration_minutes) : "";
}
const oe = q`
  :host {
    color: var(--primary-text-color);
    font-family: var(--paper-font-body1_-_font-family, Roboto, "Noto Sans", sans-serif);
    font-size: 14px;
  }
  * {
    box-sizing: border-box;
  }
  h2 {
    font-size: 20px;
    font-weight: 400;
    margin: 0;
  }
  h3 {
    font-size: 16px;
    font-weight: 500;
    margin: 16px 0 8px;
  }
  .card {
    background: var(--card-background-color, #fff);
    border-radius: var(--ha-card-border-radius, 12px);
    border: 1px solid var(--divider-color, #e0e0e0);
    padding: 16px;
    margin-bottom: 16px;
  }
  button {
    font: inherit;
    cursor: pointer;
    border-radius: 18px;
    padding: 6px 14px;
    border: 1px solid var(--divider-color, #ccc);
    background: transparent;
    color: var(--primary-color);
    font-weight: 500;
    white-space: nowrap;
  }
  button.primary {
    background: var(--primary-color);
    border-color: var(--primary-color);
    color: var(--text-primary-color, #fff);
  }
  button.danger {
    color: var(--error-color, #db4437);
  }
  button.icon {
    border: none;
    padding: 4px 8px;
    color: var(--secondary-text-color);
  }
  button:disabled {
    opacity: 0.45;
    cursor: default;
  }
  button:not(:disabled):hover {
    background: rgba(127, 127, 127, 0.12);
  }
  button.primary:not(:disabled):hover {
    filter: brightness(1.08);
    background: var(--primary-color);
  }
  .row {
    display: flex;
    gap: 8px;
    align-items: center;
    flex-wrap: wrap;
  }
  .spacer {
    flex: 1;
  }
  .grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
    gap: 12px 16px;
  }
  .wide {
    grid-column: 1 / -1;
  }
  label.field {
    display: flex;
    flex-direction: column;
    gap: 4px;
    font-size: 12px;
    color: var(--secondary-text-color);
  }
  label.field.check {
    flex-direction: row;
    align-items: flex-start;
    gap: 8px;
    font-size: 14px;
    color: var(--primary-text-color);
    padding-top: 6px;
  }
  label.field.check input {
    margin: 2px 0 0;
  }
  label.field.check .text {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  input,
  select,
  textarea {
    font: inherit;
    font-size: 14px;
    color: var(--primary-text-color);
    background: var(--secondary-background-color, #f5f5f5);
    border: 1px solid var(--divider-color, #ccc);
    border-radius: 6px;
    padding: 7px 9px;
    width: 100%;
  }
  input[type="checkbox"] {
    width: auto;
  }
  textarea {
    resize: vertical;
    min-height: 60px;
  }
  input:disabled,
  select:disabled,
  textarea:disabled {
    opacity: 0.7;
  }
  .invalid input,
  .invalid select,
  .invalid textarea {
    border-color: var(--error-color, #db4437);
  }
  .error {
    color: var(--error-color, #db4437);
    font-size: 12px;
  }
  .help {
    color: var(--secondary-text-color);
    font-size: 12px;
  }
  .muted {
    color: var(--secondary-text-color);
  }
  .badge {
    display: inline-block;
    font-size: 11px;
    border-radius: 10px;
    padding: 1px 8px;
    background: rgba(127, 127, 127, 0.15);
    color: var(--secondary-text-color);
    vertical-align: middle;
  }
  .badge.accent {
    background: var(--primary-color);
    color: var(--text-primary-color, #fff);
  }
  .badge.error {
    background: var(--error-color, #db4437);
    color: #fff;
  }
  table {
    border-collapse: collapse;
    width: 100%;
  }
  th,
  td {
    text-align: left;
    padding: 6px 8px;
    border-bottom: 1px solid var(--divider-color, #e0e0e0);
    vertical-align: top;
  }
  th {
    font-weight: 500;
    color: var(--secondary-text-color);
    font-size: 12px;
  }
  td.num,
  th.num {
    text-align: right;
    font-variant-numeric: tabular-nums;
  }
`;
function Ue(t, e, s) {
  const i = s.issues ?? [];
  return o`<label class="field ${i.length ? "invalid" : ""} ${s.wide ? "wide" : ""}">
    ${t} ${e}
    ${s.help ? o`<span class="help">${s.help}</span>` : l}
    ${i.map((n) => o`<span class="error">${n.message}</span>`)}
  </label>`;
}
function T(t, e, s, i = {}) {
  const n = i.multiline ? o`<textarea
        .value=${e ?? ""}
        ?disabled=${i.disabled}
        @input=${(r) => s(r.target.value)}
      ></textarea>` : o`<input
        type="text"
        .value=${e ?? ""}
        ?disabled=${i.disabled}
        @input=${(r) => s(r.target.value)}
      />`;
  return Ue(t, n, i);
}
function v(t, e, s, i = {}) {
  const n = o`<input
    type="number"
    inputmode="decimal"
    .value=${e == null ? "" : String(e)}
    min=${i.min ?? l}
    max=${i.max ?? l}
    step=${i.step ?? "any"}
    ?disabled=${i.disabled}
    @change=${(r) => s(r.target.value)}
  />`;
  return Ue(i.unit ? `${t} (${i.unit})` : t, n, i);
}
function pe(t, e, s, i, n = {}) {
  const r = o`<select
    ?disabled=${n.disabled}
    @change=${(a) => i(a.target.value)}
  >
    ${s.map(([a, d]) => o`<option value=${a} ?selected=${a === (e ?? "")}>${d}</option>`)}
  </select>`;
  return Ue(t, r, n);
}
function H(t, e, s, i = {}) {
  const n = i.issues ?? [];
  return o`<label class="field check ${n.length ? "invalid" : ""} ${i.wide ? "wide" : ""}">
    <input
      type="checkbox"
      .checked=${e ?? !1}
      ?disabled=${i.disabled}
      @change=${(r) => s(r.target.checked)}
    />
    <span class="text">
      ${t}
      ${i.help ? o`<span class="help">${i.help}</span>` : l}
      ${n.map((r) => o`<span class="error">${r.message}</span>`)}
    </span>
  </label>`;
}
function E(t, e, s) {
  t.dispatchEvent(new CustomEvent(e, { detail: s, bubbles: !0, composed: !0 }));
}
function w(t, e, s = !1) {
  E(t, "rs-notice", { text: e, error: s });
}
function bt(t, e) {
  const s = new Blob([JSON.stringify(e, null, 2) + `
`], { type: "application/json" }), i = URL.createObjectURL(s), n = document.createElement("a");
  n.href = i, n.download = t, document.body.appendChild(n), n.click(), n.remove(), setTimeout(() => URL.revokeObjectURL(i), 1e3);
}
function ls(t = ".json,application/json") {
  return new Promise((e) => {
    const s = document.createElement("input");
    s.type = "file", s.accept = t, s.addEventListener("change", async () => {
      const i = s.files?.[0];
      e(i ? { name: i.name, text: await i.text() } : null);
    }), s.addEventListener("cancel", () => e(null)), s.click();
  });
}
const I = {
  menu: "M3,6H21V8H3V6M3,11H21V13H3V11M3,16H21V18H3V16Z",
  back: "M20,11V13H8L13.5,18.5L12.08,19.92L4.16,12L12.08,4.08L13.5,5.5L8,11H20Z",
  up: "M7.41,15.41L12,10.83L16.59,15.41L18,14L12,8L6,14L7.41,15.41Z",
  down: "M7.41,8.58L12,13.17L16.59,8.58L18,10L12,16L6,10L7.41,8.58Z",
  close: "M19,6.41L17.59,5L12,10.59L6.41,5L5,6.41L10.59,12L5,17.59L6.41,19L12,13.41L17.59,19L19,17.59L13.41,12L19,6.41Z",
  expand: "M8.59,16.58L13.17,12L8.59,7.41L10,6L16,12L10,18L8.59,16.58Z"
};
function B(t, e = 20) {
  return o`<svg viewBox="0 0 24 24" width=${e} height=${e} aria-hidden="true">
    <path fill="currentColor" d=${t}></path>
  </svg>`;
}
var ds = Object.defineProperty, cs = Object.getOwnPropertyDescriptor, C = (t, e, s, i) => {
  for (var n = i > 1 ? void 0 : i ? cs(e, s) : e, r = t.length - 1, a; r >= 0; r--)
    (a = t[r]) && (n = (i ? a(e, s, n) : a(n)) || n);
  return i && n && ds(e, s, n), n;
};
const hs = [30, 60, 120, 300];
let A = class extends P {
  constructor() {
    super(...arguments), this.narrow = !1, this.history = [], this.busy = !1, this.showDryRun = !1, this.dry = { speed: 60, startIn: 0, autoConfirm: !1, useOven: !1 }, this.tick = 0, this.reading = "", this.receivedAt = 0;
  }
  connectedCallback() {
    super.connectedCallback(), this.timer = window.setInterval(() => this.tick += 1, 1e3), this.hass && this.subscribe();
  }
  disconnectedCallback() {
    super.disconnectedCallback(), window.clearInterval(this.timer), this.unsubscribe?.then((t) => t()).catch(() => {
    }), this.unsubscribe = void 0;
  }
  updated(t) {
    t.has("hass") && this.hass && !this.unsubscribe && this.subscribe();
    const e = this.cook;
    e?.configured && !e.active && !["done", "aborted"].includes(e.status) && this.planFinish(e);
  }
  subscribe() {
    this.unsubscribe = te.subscribe(this.hass, (t) => {
      this.receivedAt = Date.now(), t.configured && (this.history = Ft(this.history, t.history)), this.cook = t;
    }), this.unsubscribe.catch((t) => {
      this.unsubscribe = void 0, w(this, R(t), !0);
    });
  }
  /** How long the chosen recipe takes, simulated, for "ready about …". */
  async planFinish(t) {
    const e = `${t.selection.recipe}/${t.selection.estimate ?? ""}`;
    if (this.plan?.key !== e) {
      this.plan = { key: e, minutes: null };
      try {
        const s = await this.hass.callWS({
          type: "ribbesteker/recipes/simulate",
          recipe_id: t.selection.recipe,
          ...t.selection.estimate ? { estimate: t.selection.estimate } : {}
        });
        this.plan?.key === e && (this.plan = { key: e, minutes: s.total_minutes });
      } catch {
      }
    }
  }
  now() {
    return this.tick, this.cook?.configured ? Wt(this.cook, this.receivedAt, Date.now()) : Date.now();
  }
  get locale() {
    return this.hass.locale?.language ?? this.hass.language;
  }
  time(t) {
    return Vt(t, this.now(), this.locale);
  }
  async run(t, e) {
    if (!this.busy) {
      this.busy = !0;
      try {
        await t(), e && w(this, e);
      } catch (s) {
        w(this, R(s), !0);
      } finally {
        this.busy = !1;
      }
    }
  }
  service(t, e, s) {
    return this.run(() => te.service(this.hass, t, e), s);
  }
  async confirmThen(t, e, s, i) {
    await this.ask({ title: t, text: e, choices: [{ label: s, value: !0, kind: "danger" }] }) && await i();
  }
  // ----- render ------------------------------------------------------------------------
  render() {
    const t = this.cook;
    if (!t) return o`<div class="card muted">Connecting…</div>`;
    if (!t.configured)
      return o`<div class="card">
        <h2>Not set up</h2>
        <p>Add the Ribbesteker integration under Settings → Devices &amp; services, with your core thermometer.</p>
      </div>`;
    const e = ["done", "aborted"].includes(t.status);
    return o`
      ${this.renderDryRunBanner(t)}
      ${t.active || e ? this.renderCook(t, e) : this.renderStart(t)}
    `;
  }
  renderDryRunBanner(t) {
    return t.dry_run ? o`<div class="banner" role="status">
      <strong>Dry run at ${t.dry_run.speed}×</strong>
      <span>Simulated probe${t.dry_run.oven ? ", real oven" : ""}${t.dry_run.auto_confirm ? ", confirms by itself" : ""}.
        Nothing is saved.</span>
      <span class="spacer"></span>
      <button ?disabled=${this.busy} @click=${() => this.service("stop_dry_run", {}, "Dry run stopped")}>
        Stop dry run
      </button>
    </div>` : l;
  }
  renderStart(t) {
    const e = t.selection, s = e.recipes.find((r) => r.id === e.recipe), i = this.plan?.key === `${e.recipe}/${e.estimate ?? ""}` ? this.plan.minutes : null, n = e.start_time ? Date.parse(e.start_time) : this.now();
    return o`<div class="card">
      <h2>Next cook</h2>
      <div class="grid" style="margin-top: 12px">
        <label class="field">
          Recipe
          <select ?disabled=${this.busy}
            @change=${(r) => this.run(() => te.select(this.hass, { recipe: r.target.value }))}>
            ${e.recipes.map((r) => o`<option value=${r.id} ?selected=${r.id === e.recipe}>${r.name}</option>`)}
          </select>
        </label>
        ${s?.estimates.length ? o`<label class="field">
              Estimate
              <select ?disabled=${this.busy}
                @change=${(r) => this.run(() => te.select(this.hass, { estimate: r.target.value }))}>
                ${s.estimates.map((r) => o`<option value=${r.id} ?selected=${r.id === e.estimate}>${r.label}</option>`)}
              </select>
            </label>` : l}
        <label class="field">
          The food goes in at
          <input type="datetime-local" .value=${ps(e.start_time)} ?disabled=${this.busy}
            @change=${(r) => {
      const a = r.target.value;
      this.run(() => te.select(this.hass, { start_time: a ? new Date(a).toISOString() : null }));
    }} />
          <span class="help">Empty: it goes in when you press Start. With a time, the steps before (tempering,
            preheating) are planned back from it.</span>
        </label>
      </div>
      <p>
        ${i !== null ? o`About ${ie(i)} from the food going in: ready about
              <strong>${this.time(n + i * 6e4)}</strong>.` : o`<span class="muted">Working out how long it takes…</span>`}
      </p>
      ${t.probe.probes.length ? o`<div class="stat" style="margin-bottom: 16px"><div class="label">Probes</div>${this.renderProbes(t)}</div>` : l}
      <div class="row">
        <button class="primary big" ?disabled=${this.busy} @click=${() => this.service("start", {}, "Started")}>
          ${e.start_time ? "Schedule" : "Start now"}
        </button>
        <button ?disabled=${this.busy} @click=${() => this.showDryRun = !this.showDryRun}>
          ${this.showDryRun ? "Hide dry run" : "Dry run…"}
        </button>
      </div>
      ${this.showDryRun ? this.renderDryRunForm(t) : l}
    </div>`;
  }
  /** With several probes: each one, with a button to ignore it or use it again. */
  renderProbes(t) {
    const e = t.probe.probes;
    return e.map((s) => {
      const i = s.status === "ignored", n = i || Gt(s, e) ? o`<button ?disabled=${this.busy}
              aria-label=${`${i ? "Use" : "Ignore"} ${s.name}`}
              @click=${() => this.service("set_probe_trusted", { probe: s.entity, trusted: i })}>
              ${i ? "Use" : "Ignore"}
            </button>` : l;
      return o`<div class="probe">
        <span class=${s.status === "ok" || i ? "" : "probe-out"}>${Yt(s)}</span>${n}
      </div>`;
    });
  }
  renderDryRunForm(t) {
    const e = this.dry, s = (i) => this.dry = { ...this.dry, ...i };
    return o`<div class="dry">
      <h3>Dry run</h3>
      <p class="help">
        The whole cook at high speed with a simulated probe: the steps, notifications, phone buttons and your
        automations run as on the day. The real cook state comes back when it ends.
      </p>
      <div class="grid">
        <label class="field">
          Speed
          <select @change=${(i) => s({ speed: Number(i.target.value) })}>
            ${hs.map((i) => o`<option value=${i} ?selected=${i === e.speed}>${i}× (7 h in ${ie(420 / i)})</option>`)}
          </select>
        </label>
        <label class="field">
          Food goes in after (cook minutes)
          <input type="number" min="0" max="600" step="5" .value=${String(e.startIn)}
            @change=${(i) => s({ startIn: Math.max(0, Number(i.target.value) || 0) })} />
          <span class="help">0 puts it in at once. More tries the steps before the start.</span>
        </label>
        <label class="field check">
          <input type="checkbox" .checked=${e.autoConfirm}
            @change=${(i) => s({ autoConfirm: i.target.checked })} />
          <span class="text">Confirm by itself<span class="help">Every step after 2 cook minutes, instead of
            waiting for you.</span></span>
        </label>
        ${t.oven.controllable ? o`<label class="field check">
              <input type="checkbox" .checked=${e.useOven}
                @change=${(i) => s({ useOven: i.target.checked })} />
              <span class="text">Drive the oven<span class="help">Sends the oven commands to your oven. Only with a
                fake oven, or an oven you are watching.</span></span>
            </label>` : l}
      </div>
      <div class="row" style="margin-top: 12px">
        <button class="primary" ?disabled=${this.busy}
          @click=${() => this.service("dry_run", {
      speed: e.speed,
      start_in: e.startIn,
      auto_confirm: e.autoConfirm,
      use_oven: e.useOven && t.oven.controllable
    }, "Dry run started")}>
          Start dry run
        </button>
      </div>
    </div>`;
  }
  renderCook(t, e) {
    const s = this.now(), i = Zt(t);
    return o`
      <div class="card hero">
        <div class="row">
          <span class="chip ${t.status}">${Ge[t.status]}</span>
          <span class="muted">${t.recipe?.name ?? ""}${i ? ` · step ${i[0]} of ${i[1]}` : ""}</span>
        </div>
        <h1>${e ? Ge[t.status] : t.phase_name}</h1>
        ${!e && t.next_phase_at ? o`<div class="muted">
              ${t.next_phase_name ? o`Next: <strong>${t.next_phase_name}</strong>` : "The last step ends"}
              ${t.awaiting_confirm ? o`when you confirm` : o`in ${Qe(Date.parse(t.next_phase_at) - s)} (${this.time(t.next_phase_at)})`}
            </div>` : l}
        ${this.renderTodo(t)}
        ${!e && !t.probe.reading_needed ? this.renderReading(t, !1) : l}
        ${t.alerts.length ? o`<ul class="alerts">${t.alerts.map((n) => o`<li>⚠ ${Bt(n)}</li>`)}</ul>` : l}
        ${e ? o`<div class="row" style="margin-top: 16px">
              <button class="primary big" ?disabled=${this.busy}
                @click=${() => this.service("reset", {}, t.dry_run ? "Dry run ended" : void 0)}>
                ${t.dry_run ? "End dry run" : "New cook"}
              </button>
            </div>` : l}
      </div>
      ${this.renderStats(t, s, e)}
      <div class="card">${this.renderChart(t, s)}</div>
      ${this.renderTimeline(t)}
      ${e ? l : this.renderControls(t)}
    `;
  }
  renderTodo(t) {
    const e = t.oven.pending, s = t.action, i = t.probe.reading_needed;
    return !e && !s && !i ? l : o`<div class="todo ${s?.urgent ? "urgent" : ""}" role="alert">
      ${e ? o`<p>${e.text}${t.oven.failed ? o` <span class="muted">(${t.oven.failed})</span>` : l}</p>` : l}
      ${s ? o`<p>${s.text}</p>` : l}
      ${i ? o`<p>Read the core temperature and enter it.
            ${t.next_phase_at ? o`The end of this step (${this.time(t.next_phase_at)}) uses it.` : l}</p>
            ${this.renderReading(t, !0)}` : l}
      <div class="row">
        ${e ? o`<button class="primary" ?disabled=${this.busy} @click=${() => this.service("oven_set")}>Oven set</button>` : l}
        ${s && !e ? o`<button class="primary" ?disabled=${this.busy} @click=${() => this.service("confirm_step")}>Done</button>` : l}
      </div>
    </div>`;
  }
  /** A manual probe: enter the core reading here. It sets the probe helper. */
  renderReading(t, e) {
    if (!t.probe.manual || !t.probe.settable || t.dry_run || !t.active) return l;
    const s = qt(this.reading), i = async () => {
      s !== null && (await this.service("record_core_temperature", { temperature: s }, `Core ${s} °C saved`), this.reading = "");
    };
    return o`<form class="row reading" style="margin-top: ${e ? "0" : "12px"}"
        @submit=${(n) => {
      n.preventDefault(), i();
    }}>
      <label>Core reading
        <input type="text" inputmode="decimal" placeholder="°C" size="6" .value=${this.reading}
          ?disabled=${this.busy} @input=${(n) => this.reading = n.target.value} />
      </label>
      <button class=${e ? "primary" : ""} type="submit" ?disabled=${this.busy || s === null}>Save reading</button>
    </form>`;
  }
  renderStats(t, e, s) {
    const i = (u, f, m = "") => o`<div class="stat"><div class="label">${u}</div><div class="value">${f}</div><div class="sub">${m}</div></div>`, n = (u) => u === null ? "—" : `${u.toFixed(1)} °C`, r = t.oven.target, a = t.dry_run ? t.dry_run.oven_temperature : t.oven.temperature;
    let d = a !== null ? `The oven is at ${a.toFixed(0)} °C` : "";
    const c = t.dry_run && !t.dry_run.oven ? "simulated" : t.oven.controllable && t.oven.control ? "set automatically" : "set by hand";
    return d += `${d ? " · " : ""}${c}`, o`<div class="stats">
      ${i(
      "Core",
      n(t.core),
      o`${t.expected_core !== null ? `Recipe: ${n(t.expected_core)}` : ""}
          ${this.renderProbes(t)}
          ${Qt(t) ? o`<div>Estimated: the coldest probe dropped out</div>` : l}`
    )}
      ${i(
      "Rising",
      t.core_rate === null ? "—" : `${t.core_rate.toFixed(1)} °C/h`,
      t.core_eta && !s ? `Core target at ${this.time(t.core_eta)}` : ""
    )}
      ${i("Oven", r ? r.mode === "off" ? "Off" : `${r.temp} °C` : "—", r && r.mode !== "off" ? o`${r.mode === "fan" ? "Fan" : "Top and bottom"}${d ? o`<br />${d}` : ""}` : d)}
      ${i(
      s ? "Finished" : "Ready",
      this.time(t.predicted_finish),
      t.predicted_finish && !s ? `in ${Qe(Date.parse(t.predicted_finish) - e)}` : ""
    )}
    </div>`;
  }
  renderChart(t, e) {
    const c = e / 1e3, [u, f] = Kt(t, this.history, t.active ? c : 0), m = Jt(t.timeline), y = [
      100,
      ...m.map((h) => h[2] ?? 0),
      ...this.history.flatMap((h) => [h[1] ?? 0, h[2] ?? 0]),
      ...t.expected_curve.map((h) => h[1])
    ], _ = Math.ceil(Math.max(...y) / 50) * 50, k = (h) => 40 + (h - u) / (f - u) * 748, j = (h) => 12 + (1 - h / _) * 242, G = (h) => {
      let xe = "", ee = !1;
      for (const [$t, ze] of h) {
        if (ze === null) {
          ee = !1;
          continue;
        }
        xe += `${ee ? "L" : "M"}${k($t).toFixed(1)},${j(ze).toFixed(1)}`, ee = !0;
      }
      return xe;
    }, Q = m.map(([h, xe, ee]) => ee === null ? "" : `M${k(h).toFixed(1)},${j(ee).toFixed(1)}H${k(xe).toFixed(1)}`).join(""), p = f - u > 12 * 3600 ? 7200 : 3600, V = [];
    for (let h = Math.ceil(u / 3600) * 3600; h <= f; h += p) V.push(h);
    const de = [];
    for (let h = 0; h <= _; h += 50) de.push(h);
    const ye = this.history.some((h) => h[2] !== null), He = k(Math.min(Math.max(c, u), f));
    return o`
      <svg class="chart" viewBox="0 0 ${800} ${280}" role="img" aria-label="Core temperature against the recipe">
        ${de.map((h) => D`
          <line x1=${40} x2=${788} y1=${j(h)} y2=${j(h)} stroke="var(--divider-color, #ddd)" />
          <text x=${34} y=${j(h) + 4} text-anchor="end" font-size="11" fill="var(--secondary-text-color)">${h}°</text>`)}
        ${V.map((h) => D`
          <text x=${k(h)} y=${272} text-anchor="middle" font-size="11" fill="var(--secondary-text-color)">${this.time(h * 1e3)}</text>`)}
        ${t.timeline.map((h) => D`
          <line x1=${k(Date.parse(h.start) / 1e3)} x2=${k(Date.parse(h.start) / 1e3)} y1=${12} y2=${254}
            stroke="var(--divider-color, #ccc)" stroke-dasharray="3 4" />`)}
        <path d=${Q} fill="none" stroke="var(--warning-color, #ff9800)" stroke-width="1.5" stroke-dasharray="6 4" opacity="0.8" />
        ${ye ? D`<path d=${G(this.history.map((h) => [h[0], h[2]]))} fill="none" stroke="var(--warning-color, #ff9800)" stroke-width="1.5" />` : l}
        <path d=${G(t.expected_curve)} fill="none" stroke="var(--primary-color, #03a9f4)" stroke-width="2"
          stroke-dasharray="6 4" opacity="0.6" />
        <path d=${G(this.history.map((h) => [h[0], h[1]]))} fill="none" stroke="var(--primary-color, #03a9f4)" stroke-width="2.5" />
        ${t.active ? D`<line x1=${He} x2=${He} y1=${12} y2=${254} stroke="var(--error-color, #db4437)" stroke-width="1.5" />` : l}
      </svg>
      <div class="legend">
        <span><span class="swatch" style="background: var(--primary-color, #03a9f4)"></span>Core</span>
        <span style="color: var(--primary-color, #03a9f4)"><span class="swatch dashed"></span><span style="color: var(--secondary-text-color)">Recipe core</span></span>
        <span style="color: var(--warning-color, #ff9800)"><span class="swatch dashed"></span><span style="color: var(--secondary-text-color)">Oven setting</span></span>
        ${ye ? o`<span><span class="swatch" style="background: var(--warning-color, #ff9800)"></span>Oven</span>` : l}
        ${t.active ? o`<span><span class="swatch" style="background: var(--error-color, #db4437)"></span>Now</span>` : l}
      </div>
    `;
  }
  renderTimeline(t) {
    return t.timeline.length ? o`<div class="card">
      <h3 style="margin-top: 0">Timeline</h3>
      <table>
        <tr><th>Step</th><th class="num">From</th><th class="num">To</th><th class="num">Length</th></tr>
        ${t.timeline.map((e) => o`<tr class=${e.status}>
          <td>${e.status === "done" ? "✓ " : e.status === "current" ? "▶ " : ""}${e.name}</td>
          <td class="num">${this.time(e.start)}</td>
          <td class="num">${this.time(e.end)}</td>
          <td class="num">${e.end ? ie((Date.parse(e.end) - Date.parse(e.start)) / 6e4) : "—"}</td>
        </tr>`)}
      </table>
    </div>` : l;
  }
  renderControls(t) {
    return o`<div class="card">
      <div class="controls">
        <button ?disabled=${this.busy} @click=${() => this.service("extend_phase", { minutes: 15 }, "15 minutes added")}>
          +15 min
        </button>
        <button ?disabled=${this.busy}
          @click=${() => this.confirmThen(
      "Skip this step?",
      `"${t.phase_name}" ends now, without its core temperature checks.`,
      "Skip step",
      () => this.service("skip_phase")
    )}>
          Skip step
        </button>
        <span class="spacer"></span>
        <button class="danger" ?disabled=${this.busy}
          @click=${() => this.confirmThen(
      "Abort the cook?",
      "The cook stops here and the oven is turned off (if that is set up).",
      "Abort",
      () => this.service("abort")
    )}>
          Abort
        </button>
      </div>
      ${t.oven.controllable ? o`<label class="field check" style="margin-top: 12px">
            <input type="checkbox" .checked=${t.oven.control} ?disabled=${this.busy}
              @change=${(e) => this.run(() => te.ovenControl(this.hass, e.target.checked))} />
            <span class="text">Set the oven automatically<span class="help">Off: you set the oven, and the steps tell you
              what to set.</span></span>
          </label>` : l}
    </div>`;
  }
};
A.styles = [
  oe,
  q`
      .banner {
        display: flex;
        align-items: center;
        gap: 12px;
        flex-wrap: wrap;
        background: var(--info-color, #039be5);
        color: #fff;
        border-radius: 12px;
        padding: 10px 16px;
        margin-bottom: 16px;
      }
      .banner button {
        color: #fff;
        border-color: rgba(255, 255, 255, 0.7);
      }
      .hero h1 {
        font-size: 30px;
        font-weight: 400;
        margin: 8px 0 4px;
      }
      .chip {
        display: inline-block;
        border-radius: 14px;
        padding: 2px 12px;
        font-weight: 500;
        font-size: 13px;
        color: #fff;
        background: var(--secondary-text-color);
      }
      .chip.cooking,
      .chip.preparing {
        background: var(--warning-color, #ff9800);
      }
      .chip.attention {
        background: var(--warning-color, #ffa600);
        color: #000;
      }
      .chip.problem {
        background: var(--error-color, #db4437);
      }
      .chip.resting,
      .chip.done {
        background: var(--success-color, #43a047);
      }
      .chip.scheduled {
        background: var(--info-color, #039be5);
      }
      .todo {
        margin-top: 16px;
        padding: 14px 16px;
        border-radius: 12px;
        border: 2px solid var(--warning-color, #ffa600);
        background: rgba(255, 166, 0, 0.08);
      }
      .todo.urgent {
        border-color: var(--error-color, #db4437);
        background: rgba(219, 68, 55, 0.08);
        animation: pulse 1.2s ease-in-out infinite;
      }
      @keyframes pulse {
        50% {
          background: rgba(219, 68, 55, 0.2);
        }
      }
      @media (prefers-reduced-motion: reduce) {
        .todo.urgent {
          animation: none;
        }
      }
      .todo p {
        font-size: 18px;
        margin: 0 0 12px;
        line-height: 1.35;
      }
      .todo button {
        font-size: 16px;
        padding: 10px 22px;
      }
      .alerts {
        margin: 12px 0 0;
        padding: 0;
        list-style: none;
      }
      .alerts li {
        color: var(--error-color, #db4437);
        padding: 4px 0;
      }
      .stats {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
        gap: 12px;
        margin-bottom: 16px;
      }
      .stat {
        background: var(--card-background-color, #fff);
        border: 1px solid var(--divider-color, #e0e0e0);
        border-radius: 12px;
        padding: 12px 16px;
      }
      .stat .label {
        font-size: 12px;
        color: var(--secondary-text-color);
      }
      .stat .value {
        font-size: 26px;
        margin: 2px 0;
        font-variant-numeric: tabular-nums;
      }
      .stat .sub {
        font-size: 12px;
        color: var(--secondary-text-color);
      }
      .stat .probe-out {
        color: var(--error-color, #db4437);
      }
      .stat .probe {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        margin-top: 4px;
      }
      .stat .probe button {
        font-size: 12px;
        padding: 4px 10px;
      }
      svg.chart {
        width: 100%;
        height: auto;
        display: block;
      }
      .legend {
        display: flex;
        gap: 16px;
        flex-wrap: wrap;
        font-size: 12px;
        color: var(--secondary-text-color);
        margin-top: 4px;
      }
      .swatch {
        display: inline-block;
        width: 14px;
        height: 3px;
        vertical-align: middle;
        margin-right: 4px;
      }
      .swatch.dashed {
        background: repeating-linear-gradient(90deg, currentColor 0 4px, transparent 4px 7px);
      }
      tr.current td {
        font-weight: 500;
        background: rgba(127, 127, 127, 0.1);
      }
      tr.done td {
        color: var(--secondary-text-color);
      }
      .controls {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        align-items: center;
      }
      .big {
        font-size: 16px;
        padding: 10px 22px;
      }
      .dry {
        margin-top: 16px;
        padding-top: 8px;
        border-top: 1px solid var(--divider-color, #e0e0e0);
      }
    `
];
C([
  $({ attribute: !1 })
], A.prototype, "hass", 2);
C([
  $({ attribute: !1 })
], A.prototype, "ask", 2);
C([
  $({ type: Boolean })
], A.prototype, "narrow", 2);
C([
  b()
], A.prototype, "cook", 2);
C([
  b()
], A.prototype, "history", 2);
C([
  b()
], A.prototype, "busy", 2);
C([
  b()
], A.prototype, "showDryRun", 2);
C([
  b()
], A.prototype, "dry", 2);
C([
  b()
], A.prototype, "plan", 2);
C([
  b()
], A.prototype, "tick", 2);
C([
  b()
], A.prototype, "reading", 2);
A = C([
  ae("rs-cook-view")
], A);
function ps(t) {
  if (!t) return "";
  const e = new Date(t), s = (i) => String(i).padStart(2, "0");
  return `${e.getFullYear()}-${s(e.getMonth() + 1)}-${s(e.getDate())}T${s(e.getHours())}:${s(e.getMinutes())}`;
}
var us = Object.defineProperty, ms = Object.getOwnPropertyDescriptor, W = (t, e, s, i) => {
  for (var n = i > 1 ? void 0 : i ? ms(e, s) : e, r = t.length - 1, a; r >= 0; r--)
    (a = t[r]) && (n = (i ? a(e, s, n) : a(n)) || n);
  return i && n && us(e, s, n), n;
};
let O = class extends P {
  constructor() {
    super(...arguments), this.index = 0, this.count = 1, this.issues = [], this.phaseIds = [], this.disabled = !1, this.expanded = !1, this.shown = /* @__PURE__ */ new Set();
  }
  change(t) {
    E(this, "phase-change", { index: this.index, phase: t });
  }
  set(t, e) {
    this.change(N(this.phase, t, e));
  }
  setNumber(t) {
    return (e) => this.set(t, Pe(e));
  }
  /** Issues for a field, remembered as shown. */
  at(t) {
    const e = `phases[${this.index}]${t ? "." + t : ""}`;
    return this.shown.add(e), ke(this.issues, e);
  }
  render() {
    const t = this.phase, e = mt(this.issues, `phases[${this.index}]`), s = Ne(t) ? `Before the start · ${nt(t)} · oven ${it(t.oven)}` : `${nt(t)} · oven ${it(t.oven)}`;
    this.shown = /* @__PURE__ */ new Set();
    const i = this.expanded ? this.renderBody() : l, n = e.filter((r) => !this.shown.has(r.path));
    return o`<div class="card">
      <div class="head" @click=${() => {
      this.expanded = !this.expanded, E(this, "phase-toggle", { index: this.index, expanded: this.expanded });
    }}>
        <span class="chevron">${B(I.expand)}</span>
        <span class="number">${this.index + 1}.</span>
        <span class="title">
          <div class="name">
            ${t.name || t.id}
            ${t.starts_cook ? o`<span class="badge accent">Food goes in</span>` : l}
            ${t.action?.urgent ? o`<span class="badge">Urgent</span>` : l}
            ${e.length ? o`<span class="badge error">${e.length} to fix</span>` : l}
          </div>
          <div class="summary">${s}</div>
        </span>
        ${this.disabled ? l : o`<span class="row" @click=${(r) => r.stopPropagation()}>
              <button class="icon" title="Move up" ?disabled=${this.index === 0}
                @click=${() => E(this, "phase-move", { index: this.index, by: -1 })}>${B(I.up)}</button>
              <button class="icon" title="Move down" ?disabled=${this.index === this.count - 1}
                @click=${() => E(this, "phase-move", { index: this.index, by: 1 })}>${B(I.down)}</button>
              <button class="icon" title="Remove"
                @click=${() => E(this, "phase-remove", { index: this.index })}>${B(I.close)}</button>
            </span>`}
      </div>
      ${this.expanded ? o`<div class="body">
            ${n.length ? o`<div class="top-issues">${n.map(
      (r) => o`<div class="error">${r.path.replace(`phases[${this.index}]`, "") || "This phase"}: ${r.message}</div>`
    )}</div>` : l}
            <fieldset ?disabled=${this.disabled}>${i}</fieldset>
          </div>` : l}
    </div>`;
  }
  renderBody() {
    const t = this.phase, e = this.disabled, s = Ne(t);
    return o`
      <div class="grid section">
        ${T("Id", t.id, (i) => this.set("id", i), {
      issues: this.at("id"),
      disabled: e,
      help: "Lower case letters, digits and _"
    })}
        ${T("Name", t.name, (i) => this.set("name", i), { issues: this.at("name"), disabled: e })}
      </div>

      <h3>When</h3>
      <div class="grid">
        ${H("Before the start (preparation)", s, (i) => {
      let n = N(t, "before_start", i ? { lead_minutes: 15 } : void 0);
      i ? n = N(n, "duration_minutes", void 0) : n = N(n, "starts_cook", void 0), this.change(n);
    }, {
      issues: this.at("before_start"),
      disabled: e,
      help: "Planned back from the start time, e.g. take the meat out of the fridge."
    })}
        ${s ? o`
              ${v(
      "Starts before the start time",
      t.before_start?.lead_minutes,
      this.setNumber("before_start.lead_minutes"),
      { issues: this.at("before_start.lead_minutes"), disabled: e, unit: "min", min: 0 }
    )}
              ${H("Confirming it means the food is in", t.starts_cook, (i) => {
      let n = N(t, "starts_cook", i ? !0 : void 0);
      i && tt(n) !== "confirm" && (n = st(n, "confirm")), this.change(n);
    }, {
      issues: this.at("starts_cook"),
      disabled: e,
      help: "Exactly one: the last phase before the start. The cook clock starts when it is confirmed."
    })}
            ` : l}
      </div>

      <h3>Oven</h3>
      <div class="grid">
        ${pe(
      "Oven",
      is(t),
      [["keep", "Keep as it is"], ["off", "Off"], ["heat", "Heat"]],
      (i) => this.change(ns(t, i)),
      { issues: this.at("oven"), disabled: e }
    )}
        ${typeof t.oven == "object" ? o`
              ${v(
      "Temperature",
      t.oven.temp,
      this.setNumber("oven.temp"),
      {
        issues: this.at("oven.temp"),
        disabled: e,
        unit: "°C",
        min: 30,
        max: et,
        step: 5,
        help: `At most ${et} °C. Never grill: the user turns the grill on.`
      }
    )}
              ${pe(
      "Heat",
      t.oven.mode,
      [["conventional", "Top and bottom heat"], ["fan", "Fan"]],
      (i) => this.set("oven.mode", i),
      { issues: this.at("oven.mode"), disabled: e }
    )}
            ` : l}
      </div>

      ${s && !t.starts_cook ? l : this.renderEnd()}

      <h3>Action for the user</h3>
      <div class="grid">
        ${H(
      "Ask the user to do something",
      t.action !== void 0,
      (i) => this.set("action", i ? { text: "", needs_confirm: !1 } : void 0),
      { issues: this.at("action"), disabled: e }
    )}
        ${t.action ? o`
              ${T(
      "What to do",
      t.action.text,
      (i) => this.set("action.text", i),
      { issues: this.at("action.text"), disabled: e, multiline: !0, wide: !0 }
    )}
              ${H(
      "Needs Done",
      t.action.needs_confirm,
      (i) => this.set("action.needs_confirm", i),
      { issues: this.at("action.needs_confirm"), disabled: e, help: "Reminds until the user presses Done." }
    )}
              ${v(
      "Remind every",
      t.action.reminder_minutes,
      this.setNumber("action.reminder_minutes"),
      {
        issues: this.at("action.reminder_minutes"),
        disabled: e,
        unit: "min",
        min: 1,
        help: "Empty: the installation's default (5 min)."
      }
    )}
              ${H(
      "Urgent",
      t.action.urgent,
      (i) => this.set("action.urgent", i ? !0 : void 0),
      { issues: this.at("action.urgent"), disabled: e, help: "Time-critical, e.g. the grill." }
    )}
            ` : l}
      </div>

      ${s ? l : this.renderCoreRules()}
    `;
  }
  renderEnd() {
    const t = this.phase, e = this.disabled, s = tt(t), i = typeof t.end == "object" ? t.end : void 0, n = t.starts_cook ? [["confirm", "When the user confirms"]] : [["time", "After a set time"], ["confirm", "When the user confirms"], ["core", "When the core reaches a temperature"]];
    return o`
      <h3>Ends</h3>
      <div class="grid">
        ${pe(
      "Ends",
      s,
      n,
      (r) => this.change(st(t, r)),
      { issues: this.at("end"), disabled: e }
    )}
        ${s === "time" ? v(
      "Length",
      t.duration_minutes,
      this.setNumber("duration_minutes"),
      { issues: this.at("duration_minutes"), disabled: e, unit: "min", min: 1 }
    ) : v(
      "Planned length",
      t.nominal_minutes,
      this.setNumber("nominal_minutes"),
      {
        issues: this.at("nominal_minutes"),
        disabled: e,
        unit: "min",
        min: 1,
        help: "Used for the plan and the predicted finish."
      }
    )}
        ${s === "confirm" ? o`
              ${v(
      "Deadline",
      t.deadline_minutes,
      this.setNumber("deadline_minutes"),
      {
        issues: this.at("deadline_minutes"),
        disabled: e,
        unit: "min",
        min: 1,
        help: "Needed while the oven is on: what if nobody confirms?"
      }
    )}
              ${pe(
      "At the deadline",
      t.on_deadline,
      [["", "—"], ["oven_off", "Turn the oven off and keep waiting"], ["next", "Go on to the next phase"]],
      (r) => this.set("on_deadline", r || void 0),
      {
        issues: this.at("on_deadline"),
        disabled: e,
        help: '"Next" needs a next phase that turns the oven off.'
      }
    )}
            ` : l}
        ${s === "core" && i ? o`
              ${v(
      "Core at least",
      i.core_at_least,
      this.setNumber("end.core_at_least"),
      { issues: this.at("end.core_at_least"), disabled: e, unit: "°C", step: 0.5 }
    )}
              ${v(
      "Not before",
      i.min_minutes,
      this.setNumber("end.min_minutes"),
      { issues: this.at("end.min_minutes"), disabled: e, unit: "min", min: 0 }
    )}
              ${v(
      "At most",
      i.max_minutes,
      this.setNumber("end.max_minutes"),
      {
        issues: this.at("end.max_minutes"),
        disabled: e,
        unit: "min",
        min: 1,
        help: "Moves on with a warning if the core has not got there."
      }
    )}
            ` : l}
      </div>
    `;
  }
  renderCoreRules() {
    const t = this.phase, e = this.disabled, s = t.checkpoint, i = this.phaseIds.filter((n) => n !== t.id);
    return o`
      <h3>Core temperature</h3>
      <div class="grid">
        ${v(
      "Expected core at the end",
      t.expected_core_at_end,
      this.setNumber("expected_core_at_end"),
      {
        issues: this.at("expected_core_at_end"),
        disabled: e,
        unit: "°C",
        step: 0.5,
        help: "Draws the expected curve on the dashboard."
      }
    )}
        ${H(
      "Checkpoint: the core sets a later phase's length",
      s !== void 0,
      (n) => this.set("checkpoint", n ? {
        sets_duration_of: i[0] ?? "",
        table: [[50, 300], [70, 240]],
        round_minutes: 5,
        min_minutes: 120,
        max_minutes: 360
      } : void 0),
      { issues: this.at("checkpoint"), disabled: e, wide: !0 }
    )}
        ${s ? this.renderCheckpoint(s, i) : l}
        ${H(
      "Exit guard: extend while the core is low",
      t.exit_guard !== void 0,
      (n) => this.set("exit_guard", n ? { min_core: 80, extend_minutes: 15, max_extension_minutes: 60 } : void 0),
      { issues: this.at("exit_guard"), disabled: e, wide: !0 }
    )}
        ${t.exit_guard ? o`
              ${v(
      "Core at least",
      t.exit_guard.min_core,
      this.setNumber("exit_guard.min_core"),
      { issues: this.at("exit_guard.min_core"), disabled: e, unit: "°C", step: 0.5 }
    )}
              ${v(
      "Extend by",
      t.exit_guard.extend_minutes,
      this.setNumber("exit_guard.extend_minutes"),
      { issues: this.at("exit_guard.extend_minutes"), disabled: e, unit: "min", min: 1 }
    )}
              ${v(
      "At most",
      t.exit_guard.max_extension_minutes,
      this.setNumber("exit_guard.max_extension_minutes"),
      { issues: this.at("exit_guard.max_extension_minutes"), disabled: e, unit: "min", min: 1 }
    )}
            ` : l}
        ${H(
      "Warn at the end if the core is low",
      t.exit_warning !== void 0,
      (n) => this.set("exit_warning", n ? { core_below: 90 } : void 0),
      { issues: this.at("exit_warning"), disabled: e, wide: !0 }
    )}
        ${t.exit_warning ? v(
      "Warn below",
      t.exit_warning.core_below,
      this.setNumber("exit_warning.core_below"),
      { issues: this.at("exit_warning.core_below"), disabled: e, unit: "°C", step: 0.5 }
    ) : l}
      </div>
    `;
  }
  renderCheckpoint(t, e) {
    const s = this.disabled, i = t.table ?? [], n = (r, a) => (d) => this.set(`checkpoint.table[${r}][${a}]`, Pe(d) ?? 0);
    return o`
      ${pe(
      "Sets the length of",
      t.sets_duration_of,
      [["", "—"], ...e.map((r) => [r, r])],
      (r) => this.set("checkpoint.sets_duration_of", r),
      { issues: this.at("checkpoint.sets_duration_of"), disabled: s }
    )}
      ${v(
      "Round to",
      t.round_minutes,
      this.setNumber("checkpoint.round_minutes"),
      { issues: this.at("checkpoint.round_minutes"), disabled: s, unit: "min", min: 0 }
    )}
      ${v(
      "Shortest",
      t.min_minutes,
      this.setNumber("checkpoint.min_minutes"),
      { issues: this.at("checkpoint.min_minutes"), disabled: s, unit: "min", min: 1 }
    )}
      ${v(
      "Longest",
      t.max_minutes,
      this.setNumber("checkpoint.max_minutes"),
      { issues: this.at("checkpoint.max_minutes"), disabled: s, unit: "min", min: 1 }
    )}
      <div class="wide">
        <div class="help">Core at the end of this phase → length of the other phase. Straight lines between
          the points; sorted by core.</div>
        ${this.at("checkpoint.table").map((r) => o`<div class="error">${r.message}</div>`)}
        ${i.map((r, a) => o`<div class="table-row">
          ${v(
      "Core",
      r[0],
      n(a, 0),
      { issues: this.at(`checkpoint.table[${a}]`), disabled: s, unit: "°C", step: 0.5 }
    )}
          ${v("Length", r[1], n(a, 1), { disabled: s, unit: "min", min: 1 })}
          <button class="icon" title="Remove point" ?disabled=${s || i.length <= 2}
            @click=${() => this.set("checkpoint.table", i.filter((d, c) => c !== a))}>${B(I.close)}</button>
        </div>`)}
        <button ?disabled=${s} @click=${() => {
      const r = i[i.length - 1] ?? [60, 240];
      this.set("checkpoint.table", [...i, [r[0] + 10, Math.max(1, r[1] - 30)]]);
    }}>Add point</button>
      </div>
    `;
  }
};
O.styles = [
  oe,
  q`
      :host {
        display: block;
      }
      .card {
        padding: 0;
        margin-bottom: 8px;
      }
      .head {
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 8px 8px 8px 12px;
        cursor: pointer;
        user-select: none;
      }
      .head .chevron {
        transition: transform 0.15s;
        color: var(--secondary-text-color);
        display: flex;
      }
      :host([expanded]) .head .chevron {
        transform: rotate(90deg);
      }
      .head .number {
        color: var(--secondary-text-color);
        min-width: 1.5em;
      }
      .head .title {
        flex: 1;
        min-width: 0;
      }
      .head .name {
        font-weight: 500;
      }
      .head .summary {
        font-size: 12px;
        color: var(--secondary-text-color);
      }
      .body {
        padding: 4px 16px 16px;
        border-top: 1px solid var(--divider-color, #e0e0e0);
      }
      fieldset {
        border: none;
        margin: 0;
        padding: 0;
      }
      .section {
        margin-top: 8px;
      }
      .table-row {
        display: flex;
        gap: 8px;
        align-items: end;
        margin-bottom: 6px;
      }
      .table-row label {
        flex: 1;
      }
      .top-issues {
        margin: 8px 0 0;
      }
    `
];
W([
  $({ attribute: !1 })
], O.prototype, "phase", 2);
W([
  $({ type: Number })
], O.prototype, "index", 2);
W([
  $({ type: Number })
], O.prototype, "count", 2);
W([
  $({ attribute: !1 })
], O.prototype, "issues", 2);
W([
  $({ attribute: !1 })
], O.prototype, "phaseIds", 2);
W([
  $({ type: Boolean })
], O.prototype, "disabled", 2);
W([
  $({ type: Boolean, reflect: !0 })
], O.prototype, "expanded", 2);
O = W([
  ae("rs-phase-form")
], O);
var fs = Object.defineProperty, bs = Object.getOwnPropertyDescriptor, X = (t, e, s, i) => {
  for (var n = i > 1 ? void 0 : i ? bs(e, s) : e, r = t.length - 1, a; r >= 0; r--)
    (a = t[r]) && (n = (i ? a(e, s, n) : a(n)) || n);
  return i && n && fs(e, s, n), n;
};
const $s = 600;
let L = class extends P {
  constructor() {
    super(...arguments), this.valid = !1, this.runs = [], this.selected = "", this.running = !1, this.generation = 0, this.lastRun = "";
  }
  updated(t) {
    (t.has("recipe") || t.has("valid")) && this.schedule();
  }
  disconnectedCallback() {
    super.disconnectedCallback(), window.clearTimeout(this.timer);
  }
  schedule() {
    if (window.clearTimeout(this.timer), !this.valid) return;
    const t = JSON.stringify(this.recipe);
    t !== this.lastRun && (this.timer = window.setTimeout(() => {
      this.run(t);
    }, $s));
  }
  async run(t) {
    const e = ++this.generation;
    this.lastRun = t;
    const s = this.recipe, i = s.estimates?.length ? s.estimates.map((a) => ({ key: a.id, label: a.label })) : [{ key: "", label: "Simulated cook" }];
    this.running = !0;
    const n = [];
    for (const a of i) {
      try {
        n.push({ ...a, result: await S.simulate(this.hass, s, a.key || void 0) });
      } catch (d) {
        n.push({ ...a, error: R(d) });
      }
      if (e !== this.generation) return;
    }
    this.runs = n;
    const r = s.default_estimate ?? i[0].key;
    n.some((a) => a.key === this.selected) || (this.selected = r), this.running = !1;
  }
  render() {
    if (!this.valid)
      return o`<div class="card muted">Fix the recipe first: the preview runs on a valid recipe.</div>`;
    if (!this.runs.length) return o`<div class="card muted">Simulating…</div>`;
    const t = this.runs.find((e) => e.key === this.selected) ?? this.runs[0];
    return o`
      <div class="card">
        <div class="row">
          <h3 style="margin: 0">Simulated cooks</h3>
          <span class="spacer"></span>
          ${this.running ? o`<span class="muted">Updating…</span>` : l}
        </div>
        <p class="help">
          With the food in at 0:00 and a first-order heat model. Times are from the start; the steps before the
          start are not shown. Tap a row to see its timeline.
        </p>
        <table>
          <tr><th>Estimate</th><th class="num">Ready after</th><th>Lengths set by checkpoints</th><th>Warnings</th></tr>
          ${this.runs.map((e) => o`<tr class="selectable ${e === t ? "selected" : ""}"
              @click=${() => this.selected = e.key}>
            <td>${e.label}</td>
            <td class="num">${e.result ? _e(e.result.total_minutes) : "—"}</td>
            <td>${e.result ? this.durations(e.result) : o`<span class="error">${e.error}</span>`}</td>
            <td>${e.result?.alerts.length ? e.result.alerts.join(", ").replaceAll("_", " ") : "—"}</td>
          </tr>`)}
        </table>
      </div>
      ${t.result ? o`<div class="card">${this.chart(t)}</div>
            <div class="card">
              <h3 style="margin-top: 0">Timeline: ${t.label}</h3>
              <table>
                <tr><th>Phase</th><th class="num">From</th><th class="num">To</th><th class="num">Length</th></tr>
                ${t.result.timeline.map((e) => o`<tr>
                  <td>${e.name}</td>
                  <td class="num">${_e(e.start_minutes)}</td>
                  <td class="num">${e.end_minutes !== null ? _e(e.end_minutes) : "—"}</td>
                  <td class="num">${e.end_minutes !== null ? ie(e.end_minutes - e.start_minutes) : "—"}</td>
                </tr>`)}
              </table>
            </div>` : l}
    `;
  }
  durations(t) {
    const e = Object.entries(t.durations);
    if (!e.length) return "—";
    const s = (i) => this.recipe.phases.find((n) => n.id === i)?.name ?? i;
    return e.map(([i, n]) => `${s(i)}: ${ie(n)}`).join(", ");
  }
  chart(t) {
    const d = this.runs.filter((p) => p.result).map((p) => p), c = Math.max(60, ...d.map((p) => p.result.total_minutes)), u = Math.max(100, ...d.flatMap((p) => p.result.curve.points.map((V) => Math.max(V[1], V[2])))), f = Math.ceil(u / 50) * 50, m = (p) => 44 + p / c * 744, y = (p) => 12 + (1 - p / f) * 260, _ = (p, V) => p.map((de, ye) => `${ye ? "L" : "M"}${m(de[0]).toFixed(1)},${y(de[V]).toFixed(1)}`).join(" "), k = c > 720 ? 120 : 60, j = [];
    for (let p = 0; p <= c; p += k) j.push(p);
    const G = [];
    for (let p = 0; p <= f; p += 50) G.push(p);
    const Q = t.result;
    return o`
      <svg class="chart" viewBox="0 0 ${800} ${300}" role="img" aria-label="Simulated core and oven temperature">
        ${G.map((p) => D`
          <line x1=${44} x2=${788} y1=${y(p)} y2=${y(p)} stroke="var(--divider-color, #ddd)" stroke-width="1" />
          <text x=${38} y=${y(p) + 4} text-anchor="end" font-size="11" fill="var(--secondary-text-color)">${p}°</text>`)}
        ${j.map((p) => D`
          <text x=${m(p)} y=${292} text-anchor="middle" font-size="11" fill="var(--secondary-text-color)">${_e(p)}</text>`)}
        ${Q.timeline.map((p) => D`
          <line x1=${m(p.start_minutes)} x2=${m(p.start_minutes)} y1=${12} y2=${272}
            stroke="var(--divider-color, #ccc)" stroke-dasharray="3 4" />`)}
        <path d=${_(Q.curve.points, 2)} fill="none" stroke="var(--warning-color, #ff9800)" stroke-width="1.5" opacity="0.8" />
        ${d.filter((p) => p !== t).map((p) => D`
          <path d=${_(p.result.curve.points, 1)} fill="none" stroke="var(--primary-color, #03a9f4)"
            stroke-width="1.5" opacity="0.35" />`)}
        <path d=${_(Q.curve.points, 1)} fill="none" stroke="var(--primary-color, #03a9f4)" stroke-width="2.5" />
      </svg>
      <div class="legend">
        <span><span class="swatch" style="background: var(--primary-color, #03a9f4)"></span>Core: ${t.label}</span>
        ${d.length > 1 ? o`<span><span class="swatch" style="background: var(--primary-color, #03a9f4); opacity: 0.35"></span>Other estimates</span>` : l}
        <span><span class="swatch" style="background: var(--warning-color, #ff9800)"></span>Oven${Q.curve.points.some((p) => p[2] > 210) ? " (above 210 °C: the grill you turn on)" : ""}</span>
        <span>Dashed: phase starts</span>
      </div>
    `;
  }
};
L.styles = [
  oe,
  q`
      svg.chart {
        width: 100%;
        height: auto;
        display: block;
      }
      .legend {
        display: flex;
        gap: 16px;
        flex-wrap: wrap;
        font-size: 12px;
        color: var(--secondary-text-color);
        margin-top: 4px;
      }
      .swatch {
        display: inline-block;
        width: 14px;
        height: 3px;
        vertical-align: middle;
        margin-right: 4px;
      }
      tr.selectable {
        cursor: pointer;
      }
      tr.selected td {
        background: rgba(127, 127, 127, 0.1);
        font-weight: 500;
      }
    `
];
X([
  $({ attribute: !1 })
], L.prototype, "hass", 2);
X([
  $({ attribute: !1 })
], L.prototype, "recipe", 2);
X([
  $({ type: Boolean })
], L.prototype, "valid", 2);
X([
  b()
], L.prototype, "runs", 2);
X([
  b()
], L.prototype, "selected", 2);
X([
  b()
], L.prototype, "running", 2);
L = X([
  ae("rs-recipe-preview")
], L);
var vs = Object.defineProperty, gs = Object.getOwnPropertyDescriptor, x = (t, e, s, i) => {
  for (var n = i > 1 ? void 0 : i ? gs(e, s) : e, r = t.length - 1, a; r >= 0; r--)
    (a = t[r]) && (n = (i ? a(e, s, n) : a(n)) || n);
  return i && n && vs(e, s, n), n;
};
const ys = 250;
let g = class extends P {
  constructor() {
    super(...arguments), this.recipeId = null, this.narrow = !1, this.saved = "", this.isNew = !1, this.builtin = !1, this.inUse = !1, this.issues = [], this.validated = !1, this.tab = "form", this.jsonText = "", this.busy = !1, this.expanded = /* @__PURE__ */ new Set(), this.idFollowsName = !1, this.taken = [], this.validateRun = 0;
  }
  connectedCallback() {
    super.connectedCallback(), this.load();
  }
  disconnectedCallback() {
    super.disconnectedCallback(), window.clearTimeout(this.validateTimer);
  }
  async load() {
    try {
      if (this.taken = (await S.list(this.hass)).recipes.map((t) => t.id), this.recipeId) {
        const { recipe: t, builtin: e, in_use: s } = await S.get(this.hass, this.recipeId);
        this.builtin = e, this.inUse = s, this.isNew = !1, this.open(t, he(t));
      } else {
        const t = ss(me("my_recipe", this.taken));
        this.isNew = !0, this.idFollowsName = !0, this.open(t, "");
      }
    } catch (t) {
      this.loadError = R(t);
    }
  }
  open(t, e) {
    this.draft = t, this.saved = e, this.jsonText = he(t), this.jsonError = void 0, this.expanded = /* @__PURE__ */ new Set(), this.scheduleValidate();
  }
  get dirty() {
    return this.draft !== void 0 && he(this.draft) !== this.saved;
  }
  get readOnly() {
    return this.builtin;
  }
  // ----- changes -----------------------------------------------------------------
  edit(t, e = !1) {
    this.draft = t, e || (this.jsonText = he(t), this.jsonError = void 0), this.scheduleValidate();
  }
  set(t, e) {
    this.draft && this.edit(N(this.draft, t, e));
  }
  setPhases(t) {
    this.draft && this.edit({ ...this.draft, phases: t });
  }
  scheduleValidate() {
    window.clearTimeout(this.validateTimer), this.validateTimer = window.setTimeout(() => {
      this.validate();
    }, ys);
  }
  async validate() {
    if (!this.draft) return;
    const t = ++this.validateRun;
    try {
      const e = await S.validate(this.hass, this.draft);
      if (t !== this.validateRun) return;
      this.issues = e.issues, this.validated = !0;
    } catch (e) {
      t === this.validateRun && w(this, R(e), !0);
    }
  }
  get valid() {
    return this.validated && this.issues.length === 0 && !this.jsonError;
  }
  // ----- actions -------------------------------------------------------------------
  async close() {
    this.dirty && !this.readOnly && !await this.ask({
      title: "Discard changes?",
      text: "The recipe has changes that are not saved.",
      choices: [{ label: "Discard", value: !0, kind: "danger" }]
    }) || E(this, "close-editor");
  }
  async save() {
    const t = this.draft;
    if (!(!t || !this.valid || this.readOnly)) {
      if (this.isNew && this.taken.includes(t.id)) {
        w(this, `There is already a recipe with the id ${t.id}. Pick another id.`, !0);
        return;
      }
      this.busy = !0;
      try {
        await S.save(this.hass, t), this.saved = he(t), this.isNew && (this.taken = [...this.taken, t.id]), this.isNew = !1, this.recipeId = t.id, w(this, `Saved ${t.name}`);
      } catch (e) {
        w(this, R(e), !0);
      } finally {
        this.busy = !1;
      }
    }
  }
  async duplicate() {
    if (!this.draft || this.dirty && !this.readOnly && !await this.ask({
      title: "Duplicate with unsaved changes?",
      text: "The copy includes your unsaved changes. The original stays as it was saved.",
      choices: [{ label: "Duplicate", value: !0, kind: "primary" }]
    }))
      return;
    const t = pt(this.draft, this.taken);
    this.idFollowsName = !1, this.builtin = !1, this.inUse = !1, this.isNew = !0, this.recipeId = null, this.open(t, ""), w(this, "This is an unsaved copy. Change what you like and save.");
  }
  exportDraft() {
    this.draft && bt(`${this.draft.id}.json`, this.draft);
  }
  async delete() {
    const t = this.draft;
    if (!t || this.readOnly) return;
    if (this.isNew) {
      E(this, "close-editor");
      return;
    }
    if (await this.ask({
      title: "Delete recipe?",
      text: `"${t.name}" will be deleted. This cannot be undone.` + (this.inUse ? `

The running cook has its own copy and is not affected.` : ""),
      choices: [{ label: "Delete", value: !0, kind: "danger" }]
    }))
      try {
        await S.delete(this.hass, t.id), w(this, `Deleted ${t.name}`), E(this, "close-editor");
      } catch (s) {
        w(this, R(s), !0);
      }
  }
  onJsonInput(t) {
    this.jsonText = t;
    const e = ft(t);
    if ("error" in e) {
      this.jsonError = e.error;
      return;
    }
    this.jsonError = void 0, this.edit(e.recipe, !0);
  }
  // ----- rendering -------------------------------------------------------------------
  render() {
    if (this.loadError)
      return o`<div class="card error">Could not open the recipe: ${this.loadError}
        <div><button @click=${() => E(this, "close-editor")}>Back</button></div></div>`;
    const t = this.draft;
    if (!t) return o`<div class="muted">Loading…</div>`;
    const e = this.readOnly;
    return o`
      <div class="row top">
        <button class="icon" title="Back to the recipes" @click=${() => this.close()}>${B(I.back, 24)}</button>
        <h2>${t.name || t.id}</h2>
        ${this.builtin ? o`<span class="badge">Built in</span>` : l}
        ${this.inUse ? o`<span class="badge accent">In use</span>` : l}
        ${this.isNew ? o`<span class="badge">New</span>` : this.dirty && !e ? o`<span class="badge">Unsaved</span>` : l}
      </div>
      <div class="row actions">
        <button @click=${() => this.duplicate()}>Duplicate</button>
        <button @click=${() => this.exportDraft()}>Export</button>
        ${e ? l : o`<button class="danger" @click=${() => this.delete()}>${this.isNew ? "Discard" : "Delete"}</button>`}
        ${e ? l : o`<button class="primary" ?disabled=${!this.valid || !this.dirty || this.busy} @click=${() => this.save()}>
              Save
            </button>`}
      </div>
      ${e ? o`<div class="note">Built-in recipes are read-only. <b>Duplicate</b> to make your own copy to change.</div>` : l}
      ${this.inUse && !e ? o`<div class="note">The running cook uses its own copy of this recipe. Changes apply to the next cook.</div>` : l}
      <div class="tabs" role="tablist">
        ${["form", "json", "preview"].map(
      (s) => o`<button role="tab" class=${this.tab === s ? "active" : ""} @click=${() => this.tab = s}>
            ${s === "form" ? "Recipe" : s === "json" ? "JSON" : "Preview"}
          </button>`
    )}
      </div>
      ${this.renderStatus()}
      ${this.tab === "form" ? this.renderForm(t, e) : l}
      ${this.tab === "json" ? this.renderJson(e) : l}
      ${this.tab === "preview" ? o`<rs-recipe-preview .hass=${this.hass} .recipe=${t} .valid=${this.valid}></rs-recipe-preview>` : l}
    `;
  }
  renderStatus() {
    return this.jsonError ? o`<div class="status error">The JSON does not parse: ${this.jsonError}</div>` : this.validated ? this.issues.length ? o`<div class="card issues">
      <b>${this.issues.length} ${this.issues.length === 1 ? "thing" : "things"} to fix before saving</b>
      <ul>
        ${this.issues.map((t) => o`<li><b>${os(t.path, this.draft)}</b>: ${t.message}</li>`)}
      </ul>
    </div>` : o`<div class="status ok">✓ The recipe is valid.</div>` : o`<div class="status muted">Checking…</div>`;
  }
  renderJson(t) {
    return o`<textarea
      class="json"
      spellcheck="false"
      .value=${this.jsonText}
      ?readonly=${t}
      @input=${(e) => this.onJsonInput(e.target.value)}
    ></textarea>`;
  }
  renderForm(t, e) {
    const s = (r) => ke(this.issues, r), i = t.estimates ?? [], n = t.phases.map((r) => r.id);
    return o`
      <div class="card">
        <div class="grid">
          ${T("Name", t.name, (r) => {
      let a = N(t, "name", r);
      this.isNew && this.idFollowsName && (a = N(a, "id", me(ht(r) || "recipe", this.taken))), this.edit(a);
    }, { issues: s("name"), disabled: e })}
          ${T("Id", t.id, (r) => {
      this.idFollowsName = !1, this.set("id", r);
    }, {
      issues: [
        ...s("id"),
        ...this.isNew && this.taken.includes(t.id) ? [{ path: "id", message: "Already in use" }] : []
      ],
      disabled: e || !this.isNew,
      help: this.isNew ? "Lower case letters, digits and _. Cannot be changed later." : "The id cannot be changed. Duplicate to get a new one."
    })}
          ${T("Language", t.language, (r) => this.set("language", r), {
      issues: s("language"),
      disabled: e,
      help: "Of the texts, e.g. en or nb."
    })}
          ${T("Source", t.source_url, (r) => this.set("source_url", r), {
      issues: s("source_url"),
      disabled: e,
      help: "A link to the original recipe."
    })}
          ${T("Description", t.description, (r) => this.set("description", r), {
      issues: s("description"),
      disabled: e,
      multiline: !0,
      wide: !0
    })}
        </div>
      </div>

      <div class="card">
        <h3 style="margin-top: 0">Estimates</h3>
        <div class="help" style="margin-bottom: 8px">
          The user's guess before a checkpoint, e.g. how thick the rib is. Each assumes a core temperature at the
          checkpoint, which gives the first plan.
        </div>
        ${mt(this.issues, "estimates").filter((r) => r.path === "estimates").map((r) => o`<div class="error">${r.message}</div>`)}
        ${s("default_estimate").map((r) => o`<div class="error">${r.message}</div>`)}
        ${i.map((r, a) => this.renderEstimate(t, r, a, e))}
        ${e ? l : o`<button @click=${() => {
      const r = { id: me("estimate", i.map((a) => a.id)), label: "New estimate", assumed_checkpoint_core: 70 };
      this.set("estimates", [...i, r]);
    }}>Add estimate</button>`}
      </div>

      <h3>Phases</h3>
      ${ke(this.issues, "phases").map((r) => o`<div class="error">${r.message}</div>`)}
      ${t.phases.map(
      (r, a) => o`<rs-phase-form
          .phase=${r}
          .index=${a}
          .count=${t.phases.length}
          .issues=${this.issues}
          .phaseIds=${n}
          .disabled=${e}
          .expanded=${this.expanded.has(a)}
          @phase-toggle=${(d) => {
        const c = new Set(this.expanded);
        d.detail.expanded ? c.add(d.detail.index) : c.delete(d.detail.index), this.expanded = c;
      }}
          @phase-change=${(d) => {
        const c = t.phases.slice();
        c[d.detail.index] = d.detail.phase, this.setPhases(c);
      }}
          @phase-move=${(d) => {
        const { index: c, by: u } = d.detail;
        this.setPhases(as(t.phases, c, u));
        const f = new Set(this.expanded), m = f.has(c), y = f.has(c + u);
        f.delete(c), f.delete(c + u), m && f.add(c + u), y && f.add(c), this.expanded = f;
      }}
          @phase-remove=${(d) => this.removePhase(d.detail.index)}
        ></rs-phase-form>`
    )}
      ${e ? l : o`<button @click=${() => {
      const r = t.phases.slice(), a = Math.max(0, r.length - 1);
      r.splice(a, 0, rs(n)), this.setPhases(r), this.expanded = /* @__PURE__ */ new Set([a]);
    }}>Add phase</button>`}
    `;
  }
  async removePhase(t) {
    const e = this.draft;
    if (!e) return;
    const s = e.phases[t];
    await this.ask({
      title: "Remove phase?",
      text: `Remove "${s.name || s.id}" from the recipe?`,
      choices: [{ label: "Remove", value: !0, kind: "danger" }]
    }) && (this.setPhases(e.phases.filter((n, r) => r !== t)), this.expanded = new Set([...this.expanded].filter((n) => n !== t).map((n) => n > t ? n - 1 : n)));
  }
  renderEstimate(t, e, s, i) {
    const n = (a) => ke(this.issues, `estimates[${s}].${a}`), r = (t.default_estimate ?? t.estimates?.[0]?.id) === e.id;
    return o`<div class="estimate">
      ${T("Id", e.id, (a) => this.set(`estimates[${s}].id`, a), { issues: n("id"), disabled: i })}
      ${T("Label", e.label, (a) => this.set(`estimates[${s}].label`, a), { issues: n("label"), disabled: i })}
      ${v(
      "Core at checkpoint",
      e.assumed_checkpoint_core,
      (a) => this.set(`estimates[${s}].assumed_checkpoint_core`, Pe(a)),
      { issues: n("assumed_checkpoint_core"), disabled: i, unit: "°C", step: 0.5 }
    )}
      <label class="default">
        <input type="radio" name="default" .checked=${r} ?disabled=${i}
          @change=${() => this.set("default_estimate", e.id)} />
        Default
      </label>
      ${i ? o`<span></span>` : o`<button class="icon" title="Remove estimate" @click=${() => {
      const a = ge(t.estimates ?? []).filter((c, u) => u !== s);
      let d = N(t, "estimates", a.length ? a : void 0);
      t.default_estimate === e.id && (d = N(d, "default_estimate", void 0)), this.edit(d);
    }}>${B(I.close)}</button>`}
    </div>`;
  }
};
g.styles = [
  oe,
  q`
      .top {
        margin-bottom: 8px;
        flex-wrap: nowrap;
      }
      .actions {
        justify-content: flex-end;
        margin-bottom: 12px;
      }
      .top h2 {
        overflow: hidden;
        text-overflow: ellipsis;
      }
      .tabs {
        display: flex;
        gap: 4px;
        border-bottom: 1px solid var(--divider-color, #e0e0e0);
        margin-bottom: 16px;
      }
      .tabs button {
        border: none;
        border-radius: 0;
        border-bottom: 2px solid transparent;
        color: var(--secondary-text-color);
        padding: 8px 16px;
      }
      .tabs button.active {
        color: var(--primary-color);
        border-bottom-color: var(--primary-color);
      }
      .status {
        font-size: 13px;
        margin: -4px 0 12px;
      }
      .status.ok {
        color: var(--success-color, #43a047);
      }
      .issues {
        border-color: var(--error-color, #db4437);
      }
      .issues ul {
        margin: 4px 0 0;
        padding-left: 18px;
      }
      .issues code {
        font-size: 12px;
      }
      textarea.json {
        font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
        font-size: 13px;
        min-height: 60vh;
        white-space: pre;
        tab-size: 2;
      }
      .note {
        background: rgba(127, 127, 127, 0.1);
        border-radius: 8px;
        padding: 10px 14px;
        margin-bottom: 16px;
      }
      .estimate {
        display: grid;
        grid-template-columns: 1fr 2fr 1fr auto auto;
        gap: 8px;
        align-items: end;
        margin-bottom: 8px;
      }
      .estimate .default {
        padding-bottom: 8px;
        font-size: 13px;
        display: flex;
        gap: 4px;
        align-items: center;
      }
      @media (max-width: 600px) {
        .estimate {
          grid-template-columns: 1fr 1fr;
        }
      }
    `
];
x([
  $({ attribute: !1 })
], g.prototype, "hass", 2);
x([
  $({ attribute: !1 })
], g.prototype, "ask", 2);
x([
  $({ attribute: !1 })
], g.prototype, "recipeId", 2);
x([
  $({ type: Boolean })
], g.prototype, "narrow", 2);
x([
  b()
], g.prototype, "draft", 2);
x([
  b()
], g.prototype, "saved", 2);
x([
  b()
], g.prototype, "isNew", 2);
x([
  b()
], g.prototype, "builtin", 2);
x([
  b()
], g.prototype, "inUse", 2);
x([
  b()
], g.prototype, "issues", 2);
x([
  b()
], g.prototype, "validated", 2);
x([
  b()
], g.prototype, "tab", 2);
x([
  b()
], g.prototype, "jsonText", 2);
x([
  b()
], g.prototype, "jsonError", 2);
x([
  b()
], g.prototype, "busy", 2);
x([
  b()
], g.prototype, "loadError", 2);
x([
  b()
], g.prototype, "expanded", 2);
g = x([
  ae("rs-recipe-editor")
], g);
var xs = Object.defineProperty, _s = Object.getOwnPropertyDescriptor, le = (t, e, s, i) => {
  for (var n = i > 1 ? void 0 : i ? _s(e, s) : e, r = t.length - 1, a; r >= 0; r--)
    (a = t[r]) && (n = (i ? a(e, s, n) : a(n)) || n);
  return i && n && xs(e, s, n), n;
};
let F = class extends P {
  constructor() {
    super(...arguments), this.busy = !1;
  }
  connectedCallback() {
    super.connectedCallback(), this.load();
  }
  async load() {
    try {
      this.recipes = (await S.list(this.hass)).recipes, this.error = void 0;
    } catch (t) {
      this.error = R(t);
    }
  }
  open(t) {
    E(this, "open-recipe", { id: t });
  }
  async run(t) {
    this.busy = !0;
    try {
      await t();
    } catch (e) {
      w(this, R(e), !0);
    } finally {
      this.busy = !1, await this.load();
    }
  }
  duplicate(t) {
    return this.run(async () => {
      const { recipe: e } = await S.get(this.hass, t.id), s = pt(e, this.recipes?.map((n) => n.id) ?? []), { recipe_id: i } = await S.save(this.hass, s);
      w(this, `Saved a copy: ${s.name}`), this.open(i);
    });
  }
  export(t) {
    return this.run(async () => {
      const { filename: e, recipe: s } = await S.export(this.hass, t.id);
      bt(e, s);
    });
  }
  async delete(t) {
    await this.ask({
      title: "Delete recipe?",
      text: `"${t.name}" will be deleted. This cannot be undone; export it first if you may want it back.` + (t.in_use ? `

The running cook has its own copy and is not affected.` : ""),
      choices: [{ label: "Delete", value: !0, kind: "danger" }]
    }) && await this.run(async () => {
      await S.delete(this.hass, t.id), w(this, `Deleted ${t.name}`);
    });
  }
  async import() {
    const t = await ls();
    if (!t) return;
    const e = ft(t.text);
    if ("error" in e) {
      w(this, `${t.name} is not valid JSON: ${e.error}`, !0);
      return;
    }
    const s = e.recipe, i = this.recipes?.find((r) => r.id === s.id);
    let n = "keep_both";
    if (i) {
      const r = i.builtin ? [{ label: "Import as a copy", value: "keep_both", kind: "primary" }] : [
        { label: "Keep both", value: "keep_both" },
        { label: "Replace", value: "replace", kind: "danger" }
      ], a = await this.ask({
        title: "A recipe with this id exists",
        text: i.builtin ? `"${i.name}" is built in and cannot be replaced. The import gets a new id.` : `"${i.name}" has the id ${i.id}. Replace it, or keep both (the import gets a new id)?`,
        choices: r
      });
      if (!a) return;
      n = a;
    }
    await this.run(async () => {
      const { recipe_id: r } = await S.import(this.hass, s, n);
      w(this, `Imported ${s.name ?? r}`);
    });
  }
  render() {
    if (this.error)
      return o`<div class="card error">Could not load the recipes: ${this.error}</div>`;
    if (!this.recipes) return o`<div class="muted">Loading…</div>`;
    const t = this.recipes.filter((s) => s.builtin), e = this.recipes.filter((s) => !s.builtin);
    return o`
      <div class="row toolbar">
        <h2>Recipes</h2>
        <span class="spacer"></span>
        <button ?disabled=${this.busy} @click=${() => this.import()}>Import</button>
        <button class="primary" ?disabled=${this.busy} @click=${() => this.open(null)}>New recipe</button>
      </div>
      <h3>Your recipes</h3>
      ${e.length ? e.map((s) => this.renderRecipe(s)) : o`<div class="card muted">
            None yet. Duplicate a built-in recipe to change it, or import a JSON file.
          </div>`}
      <h3>Built in</h3>
      ${t.map((s) => this.renderRecipe(s))}
    `;
  }
  renderRecipe(t) {
    return o`<div class="card recipe">
      <div class="text" @click=${() => this.open(t.id)}>
        <div class="name">
          ${t.name}
          ${t.in_use ? o`<span class="badge accent">In use</span>` : l}
          ${t.language ? o`<span class="badge">${t.language}</span>` : l}
        </div>
        <code>${t.id}</code>
        ${t.description ? o`<div class="description">${t.description}</div>` : l}
      </div>
      <div class="actions">
        <button ?disabled=${this.busy} @click=${() => this.open(t.id)}>${t.builtin ? "View" : "Edit"}</button>
        <button ?disabled=${this.busy} @click=${() => this.duplicate(t)}>Duplicate</button>
        <button ?disabled=${this.busy} @click=${() => this.export(t)}>Export</button>
        ${t.builtin ? l : o`<button class="danger" ?disabled=${this.busy} @click=${() => this.delete(t)}>Delete</button>`}
      </div>
    </div>`;
  }
};
F.styles = [
  oe,
  q`
      .toolbar {
        margin-bottom: 16px;
      }
      .recipe {
        display: flex;
        gap: 16px;
        align-items: flex-start;
        flex-wrap: wrap;
        padding: 14px 16px;
      }
      .recipe .text {
        flex: 1 1 280px;
        min-width: 0;
        cursor: pointer;
      }
      .recipe .name {
        font-size: 16px;
        font-weight: 500;
        margin-bottom: 4px;
      }
      .recipe .description {
        color: var(--secondary-text-color);
        line-height: 1.35;
        margin-top: 4px;
      }
      .recipe .actions {
        display: flex;
        gap: 4px;
        flex-wrap: wrap;
      }
      code {
        font-size: 12px;
        color: var(--secondary-text-color);
      }
    `
];
le([
  $({ attribute: !1 })
], F.prototype, "hass", 2);
le([
  $({ attribute: !1 })
], F.prototype, "ask", 2);
le([
  b()
], F.prototype, "recipes", 2);
le([
  b()
], F.prototype, "error", 2);
le([
  b()
], F.prototype, "busy", 2);
F = le([
  ae("rs-recipe-list")
], F);
var ws = Object.defineProperty, ks = Object.getOwnPropertyDescriptor, Y = (t, e, s, i) => {
  for (var n = i > 1 ? void 0 : i ? ks(e, s) : e, r = t.length - 1, a; r >= 0; r--)
    (a = t[r]) && (n = (i ? a(e, s, n) : a(n)) || n);
  return i && n && ws(e, s, n), n;
};
let M = class extends P {
  constructor() {
    super(...arguments), this.narrow = !1, this.tab = "cook", this.view = { name: "list" }, this.onNotice = (t) => {
      this.notice = t.detail, window.clearTimeout(this.noticeTimer), this.noticeTimer = window.setTimeout(() => this.notice = void 0, t.detail.error ? 8e3 : 3500);
    }, this.ask = (t) => new Promise((e) => {
      this.dialog = { ...t, resolve: e };
    });
  }
  connectedCallback() {
    super.connectedCallback(), this.addEventListener("rs-notice", this.onNotice);
  }
  disconnectedCallback() {
    super.disconnectedCallback(), this.removeEventListener("rs-notice", this.onNotice);
  }
  answer(t) {
    const e = this.dialog;
    this.dialog = void 0, e?.resolve(t);
  }
  render() {
    return this.hass ? o`
      <header>
        ${this.narrow ? o`<button class="icon" title="Menu" @click=${() => E(this, "hass-toggle-menu")}>
              ${B(I.menu, 24)}
            </button>` : l}
        <span class="title">Ribbesteker</span>
        <nav role="tablist">
          ${["cook", "recipes"].map(
      (t) => o`<button role="tab" aria-selected=${this.tab === t} @click=${() => this.tab = t}>
              ${t === "cook" ? "Cook" : "Recipes"}
            </button>`
    )}
        </nav>
      </header>
      <main>
        ${this.tab === "cook" ? o`<rs-cook-view .hass=${this.hass} .ask=${this.ask} .narrow=${this.narrow}></rs-cook-view>` : this.view.name === "list" ? o`<rs-recipe-list
              .hass=${this.hass}
              .ask=${this.ask}
              @open-recipe=${(t) => this.view = { name: "editor", recipeId: t.detail.id }}
            ></rs-recipe-list>` : o`<rs-recipe-editor
              .hass=${this.hass}
              .ask=${this.ask}
              .recipeId=${this.view.recipeId}
              .narrow=${this.narrow}
              @close-editor=${() => this.view = { name: "list" }}
            ></rs-recipe-editor>`}
      </main>
      ${this.notice ? o`<div class="notice ${this.notice.error ? "error" : ""}" role="status">${this.notice.text}</div>` : l}
      ${this.dialog ? o`<div class="scrim" @click=${(t) => t.target === t.currentTarget && this.answer(null)}>
            <div class="dialog" role="dialog" aria-modal="true">
              <h2>${this.dialog.title}</h2>
              <p>${this.dialog.text}</p>
              <div class="row">
                <button @click=${() => this.answer(null)}>Cancel</button>
                ${this.dialog.choices.map(
      (t) => o`<button class=${t.kind ?? ""} @click=${() => this.answer(t.value)}>${t.label}</button>`
    )}
              </div>
            </div>
          </div>` : l}
    ` : l;
  }
};
M.styles = [
  oe,
  q`
      :host {
        display: block;
        min-height: 100vh;
        background: var(--primary-background-color, #fafafa);
      }
      header {
        display: flex;
        align-items: center;
        gap: 8px;
        height: var(--header-height, 56px);
        padding: 0 12px;
        background: var(--app-header-background-color, var(--primary-color));
        color: var(--app-header-text-color, #fff);
        position: sticky;
        top: 0;
        z-index: 2;
      }
      header .title {
        font-size: 20px;
        margin-left: 4px;
      }
      header button.icon {
        color: inherit;
      }
      nav {
        display: flex;
        gap: 4px;
        margin-left: 16px;
        align-self: stretch;
      }
      nav button {
        border: none;
        border-radius: 0;
        color: inherit;
        opacity: 0.75;
        padding: 0 14px;
        border-bottom: 3px solid transparent;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        font-size: 13px;
      }
      nav button[aria-selected="true"] {
        opacity: 1;
        border-bottom-color: currentColor;
      }
      nav button:not(:disabled):hover {
        background: rgba(255, 255, 255, 0.12);
      }
      main {
        max-width: 1100px;
        margin: 0 auto;
        padding: 16px;
      }
      .notice {
        position: fixed;
        left: 50%;
        bottom: 24px;
        transform: translateX(-50%);
        background: var(--primary-text-color, #333);
        color: var(--primary-background-color, #fff);
        padding: 10px 18px;
        border-radius: 8px;
        z-index: 10;
        max-width: 90vw;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.3);
      }
      .notice.error {
        background: var(--error-color, #db4437);
        color: #fff;
      }
      .scrim {
        position: fixed;
        inset: 0;
        background: rgba(0, 0, 0, 0.4);
        display: flex;
        align-items: center;
        justify-content: center;
        z-index: 20;
        padding: 16px;
      }
      .dialog {
        background: var(--card-background-color, #fff);
        border-radius: 12px;
        padding: 20px;
        max-width: 480px;
        width: 100%;
        box-shadow: 0 4px 24px rgba(0, 0, 0, 0.3);
      }
      .dialog p {
        white-space: pre-line;
        line-height: 1.4;
      }
      .dialog .row {
        justify-content: flex-end;
      }
    `
];
Y([
  $({ attribute: !1 })
], M.prototype, "hass", 2);
Y([
  $({ type: Boolean })
], M.prototype, "narrow", 2);
Y([
  b()
], M.prototype, "tab", 2);
Y([
  b()
], M.prototype, "view", 2);
Y([
  b()
], M.prototype, "notice", 2);
Y([
  b()
], M.prototype, "dialog", 2);
M = Y([
  ae("ribbesteker-panel")
], M);
export {
  M as RibbestekerPanel
};
