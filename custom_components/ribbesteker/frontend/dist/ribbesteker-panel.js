const pe = globalThis, ye = pe.ShadowRoot && (pe.ShadyCSS === void 0 || pe.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, we = /* @__PURE__ */ Symbol(), Te = /* @__PURE__ */ new WeakMap();
let Ze = class {
  constructor(e, s, i) {
    if (this._$cssResult$ = !0, i !== we) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
    this.cssText = e, this.t = s;
  }
  get styleSheet() {
    let e = this.o;
    const s = this.t;
    if (ye && e === void 0) {
      const i = s !== void 0 && s.length === 1;
      i && (e = Te.get(s)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), i && Te.set(s, e));
    }
    return e;
  }
  toString() {
    return this.cssText;
  }
};
const ot = (t) => new Ze(typeof t == "string" ? t : t + "", void 0, we), K = (t, ...e) => {
  const s = t.length === 1 ? t[0] : e.reduce((i, n, r) => i + ((a) => {
    if (a._$cssResult$ === !0) return a.cssText;
    if (typeof a == "number") return a;
    throw Error("Value passed to 'css' function must be a 'css' function result: " + a + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
  })(n) + t[r + 1], t[0]);
  return new Ze(s, t, we);
}, dt = (t, e) => {
  if (ye) t.adoptedStyleSheets = e.map((s) => s instanceof CSSStyleSheet ? s : s.styleSheet);
  else for (const s of e) {
    const i = document.createElement("style"), n = pe.litNonce;
    n !== void 0 && i.setAttribute("nonce", n), i.textContent = s.cssText, t.appendChild(i);
  }
}, Le = ye ? (t) => t : (t) => t instanceof CSSStyleSheet ? ((e) => {
  let s = "";
  for (const i of e.cssRules) s += i.cssText;
  return ot(s);
})(t) : t;
const { is: lt, defineProperty: ct, getOwnPropertyDescriptor: ht, getOwnPropertyNames: pt, getOwnPropertySymbols: ut, getPrototypeOf: mt } = Object, $e = globalThis, Re = $e.trustedTypes, ft = Re ? Re.emptyScript : "", $t = $e.reactiveElementPolyfillSupport, Q = (t, e) => t, me = { toAttribute(t, e) {
  switch (e) {
    case Boolean:
      t = t ? ft : null;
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
} }, ke = (t, e) => !lt(t, e), Me = { attribute: !0, type: String, converter: me, reflect: !1, useDefault: !1, hasChanged: ke };
Symbol.metadata ??= /* @__PURE__ */ Symbol("metadata"), $e.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
let F = class extends HTMLElement {
  static addInitializer(e) {
    this._$Ei(), (this.l ??= []).push(e);
  }
  static get observedAttributes() {
    return this.finalize(), this._$Eh && [...this._$Eh.keys()];
  }
  static createProperty(e, s = Me) {
    if (s.state && (s.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(e) && ((s = Object.create(s)).wrapped = !0), this.elementProperties.set(e, s), !s.noAccessor) {
      const i = /* @__PURE__ */ Symbol(), n = this.getPropertyDescriptor(e, i, s);
      n !== void 0 && ct(this.prototype, e, n);
    }
  }
  static getPropertyDescriptor(e, s, i) {
    const { get: n, set: r } = ht(this.prototype, e) ?? { get() {
      return this[s];
    }, set(a) {
      this[s] = a;
    } };
    return { get: n, set(a) {
      const l = n?.call(this);
      r?.call(this, a), this.requestUpdate(e, l, i);
    }, configurable: !0, enumerable: !0 };
  }
  static getPropertyOptions(e) {
    return this.elementProperties.get(e) ?? Me;
  }
  static _$Ei() {
    if (this.hasOwnProperty(Q("elementProperties"))) return;
    const e = mt(this);
    e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
  }
  static finalize() {
    if (this.hasOwnProperty(Q("finalized"))) return;
    if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(Q("properties"))) {
      const s = this.properties, i = [...pt(s), ...ut(s)];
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
      for (const n of i) s.unshift(Le(n));
    } else e !== void 0 && s.push(Le(e));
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
    return dt(e, this.constructor.elementStyles), e;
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
      const r = (i.converter?.toAttribute !== void 0 ? i.converter : me).toAttribute(s, i.type);
      this._$Em = e, r == null ? this.removeAttribute(n) : this.setAttribute(n, r), this._$Em = null;
    }
  }
  _$AK(e, s) {
    const i = this.constructor, n = i._$Eh.get(e);
    if (n !== void 0 && this._$Em !== n) {
      const r = i.getPropertyOptions(n), a = typeof r.converter == "function" ? { fromAttribute: r.converter } : r.converter?.fromAttribute !== void 0 ? r.converter : me;
      this._$Em = n;
      const l = a.fromAttribute(s, r.type);
      this[n] = l ?? this._$Ej?.get(n) ?? l, this._$Em = null;
    }
  }
  requestUpdate(e, s, i, n = !1, r) {
    if (e !== void 0) {
      const a = this.constructor;
      if (n === !1 && (r = this[e]), i ??= a.getPropertyOptions(e), !((i.hasChanged ?? ke)(r, s) || i.useDefault && i.reflect && r === this._$Ej?.get(e) && !this.hasAttribute(a._$Eu(e, i)))) return;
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
        const { wrapped: a } = r, l = this[n];
        a !== !0 || this._$AL.has(n) || l === void 0 || this.C(n, void 0, r, l);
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
F.elementStyles = [], F.shadowRootOptions = { mode: "open" }, F[Q("elementProperties")] = /* @__PURE__ */ new Map(), F[Q("finalized")] = /* @__PURE__ */ new Map(), $t?.({ ReactiveElement: F }), ($e.reactiveElementVersions ??= []).push("2.1.2");
const Ae = globalThis, je = (t) => t, fe = Ae.trustedTypes, Ue = fe ? fe.createPolicy("lit-html", { createHTML: (t) => t }) : void 0, qe = "$lit$", T = `lit$${Math.random().toFixed(9).slice(2)}$`, Ye = "?" + T, bt = `<${Ye}>`, I = document, te = () => I.createComment(""), se = (t) => t === null || typeof t != "object" && typeof t != "function", Ee = Array.isArray, vt = (t) => Ee(t) || typeof t?.[Symbol.iterator] == "function", ve = `[ 	
\f\r]`, Y = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, De = /-->/g, He = />/g, D = RegExp(`>|${ve}(?:([^\\s"'>=/]+)(${ve}*=${ve}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`, "g"), ze = /'/g, Ie = /"/g, Xe = /^(?:script|style|textarea|title)$/i, Ge = (t) => (e, ...s) => ({ _$litType$: t, strings: e, values: s }), o = Ge(1), ce = Ge(2), V = /* @__PURE__ */ Symbol.for("lit-noChange"), c = /* @__PURE__ */ Symbol.for("lit-nothing"), Be = /* @__PURE__ */ new WeakMap(), H = I.createTreeWalker(I, 129);
function Qe(t, e) {
  if (!Ee(t) || !t.hasOwnProperty("raw")) throw Error("invalid template strings array");
  return Ue !== void 0 ? Ue.createHTML(e) : e;
}
const gt = (t, e) => {
  const s = t.length - 1, i = [];
  let n, r = e === 2 ? "<svg>" : e === 3 ? "<math>" : "", a = Y;
  for (let l = 0; l < s; l++) {
    const d = t[l];
    let u, m, p = -1, x = 0;
    for (; x < d.length && (a.lastIndex = x, m = a.exec(d), m !== null); ) x = a.lastIndex, a === Y ? m[1] === "!--" ? a = De : m[1] !== void 0 ? a = He : m[2] !== void 0 ? (Xe.test(m[2]) && (n = RegExp("</" + m[2], "g")), a = D) : m[3] !== void 0 && (a = D) : a === D ? m[0] === ">" ? (a = n ?? Y, p = -1) : m[1] === void 0 ? p = -2 : (p = a.lastIndex - m[2].length, u = m[1], a = m[3] === void 0 ? D : m[3] === '"' ? Ie : ze) : a === Ie || a === ze ? a = D : a === De || a === He ? a = Y : (a = D, n = void 0);
    const _ = a === D && t[l + 1].startsWith("/>") ? " " : "";
    r += a === Y ? d + bt : p >= 0 ? (i.push(u), d.slice(0, p) + qe + d.slice(p) + T + _) : d + T + (p === -2 ? l : _);
  }
  return [Qe(t, r + (t[s] || "<?>") + (e === 2 ? "</svg>" : e === 3 ? "</math>" : "")), i];
};
class ie {
  constructor({ strings: e, _$litType$: s }, i) {
    let n;
    this.parts = [];
    let r = 0, a = 0;
    const l = e.length - 1, d = this.parts, [u, m] = gt(e, s);
    if (this.el = ie.createElement(u, i), H.currentNode = this.el.content, s === 2 || s === 3) {
      const p = this.el.content.firstChild;
      p.replaceWith(...p.childNodes);
    }
    for (; (n = H.nextNode()) !== null && d.length < l; ) {
      if (n.nodeType === 1) {
        if (n.hasAttributes()) for (const p of n.getAttributeNames()) if (p.endsWith(qe)) {
          const x = m[a++], _ = n.getAttribute(p).split(T), W = /([.?@])?(.*)/.exec(x);
          d.push({ type: 1, index: r, name: W[2], strings: _, ctor: W[1] === "." ? _t : W[1] === "?" ? yt : W[1] === "@" ? wt : be }), n.removeAttribute(p);
        } else p.startsWith(T) && (d.push({ type: 6, index: r }), n.removeAttribute(p));
        if (Xe.test(n.tagName)) {
          const p = n.textContent.split(T), x = p.length - 1;
          if (x > 0) {
            n.textContent = fe ? fe.emptyScript : "";
            for (let _ = 0; _ < x; _++) n.append(p[_], te()), H.nextNode(), d.push({ type: 2, index: ++r });
            n.append(p[x], te());
          }
        }
      } else if (n.nodeType === 8) if (n.data === Ye) d.push({ type: 2, index: r });
      else {
        let p = -1;
        for (; (p = n.data.indexOf(T, p + 1)) !== -1; ) d.push({ type: 7, index: r }), p += T.length - 1;
      }
      r++;
    }
  }
  static createElement(e, s) {
    const i = I.createElement("template");
    return i.innerHTML = e, i;
  }
}
function J(t, e, s = t, i) {
  if (e === V) return e;
  let n = i !== void 0 ? s._$Co?.[i] : s._$Cl;
  const r = se(e) ? void 0 : e._$litDirective$;
  return n?.constructor !== r && (n?._$AO?.(!1), r === void 0 ? n = void 0 : (n = new r(t), n._$AT(t, s, i)), i !== void 0 ? (s._$Co ??= [])[i] = n : s._$Cl = n), n !== void 0 && (e = J(t, n._$AS(t, e.values), n, i)), e;
}
class xt {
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
    const { el: { content: s }, parts: i } = this._$AD, n = (e?.creationScope ?? I).importNode(s, !0);
    H.currentNode = n;
    let r = H.nextNode(), a = 0, l = 0, d = i[0];
    for (; d !== void 0; ) {
      if (a === d.index) {
        let u;
        d.type === 2 ? u = new ne(r, r.nextSibling, this, e) : d.type === 1 ? u = new d.ctor(r, d.name, d.strings, this, e) : d.type === 6 && (u = new kt(r, this, e)), this._$AV.push(u), d = i[++l];
      }
      a !== d?.index && (r = H.nextNode(), a++);
    }
    return H.currentNode = I, n;
  }
  p(e) {
    let s = 0;
    for (const i of this._$AV) i !== void 0 && (i.strings !== void 0 ? (i._$AI(e, i, s), s += i.strings.length - 2) : i._$AI(e[s])), s++;
  }
}
class ne {
  get _$AU() {
    return this._$AM?._$AU ?? this._$Cv;
  }
  constructor(e, s, i, n) {
    this.type = 2, this._$AH = c, this._$AN = void 0, this._$AA = e, this._$AB = s, this._$AM = i, this.options = n, this._$Cv = n?.isConnected ?? !0;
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
    e = J(this, e, s), se(e) ? e === c || e == null || e === "" ? (this._$AH !== c && this._$AR(), this._$AH = c) : e !== this._$AH && e !== V && this._(e) : e._$litType$ !== void 0 ? this.$(e) : e.nodeType !== void 0 ? this.T(e) : vt(e) ? this.k(e) : this._(e);
  }
  O(e) {
    return this._$AA.parentNode.insertBefore(e, this._$AB);
  }
  T(e) {
    this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
  }
  _(e) {
    this._$AH !== c && se(this._$AH) ? this._$AA.nextSibling.data = e : this.T(I.createTextNode(e)), this._$AH = e;
  }
  $(e) {
    const { values: s, _$litType$: i } = e, n = typeof i == "number" ? this._$AC(e) : (i.el === void 0 && (i.el = ie.createElement(Qe(i.h, i.h[0]), this.options)), i);
    if (this._$AH?._$AD === n) this._$AH.p(s);
    else {
      const r = new xt(n, this), a = r.u(this.options);
      r.p(s), this.T(a), this._$AH = r;
    }
  }
  _$AC(e) {
    let s = Be.get(e.strings);
    return s === void 0 && Be.set(e.strings, s = new ie(e)), s;
  }
  k(e) {
    Ee(this._$AH) || (this._$AH = [], this._$AR());
    const s = this._$AH;
    let i, n = 0;
    for (const r of e) n === s.length ? s.push(i = new ne(this.O(te()), this.O(te()), this, this.options)) : i = s[n], i._$AI(r), n++;
    n < s.length && (this._$AR(i && i._$AB.nextSibling, n), s.length = n);
  }
  _$AR(e = this._$AA.nextSibling, s) {
    for (this._$AP?.(!1, !0, s); e !== this._$AB; ) {
      const i = je(e).nextSibling;
      je(e).remove(), e = i;
    }
  }
  setConnected(e) {
    this._$AM === void 0 && (this._$Cv = e, this._$AP?.(e));
  }
}
class be {
  get tagName() {
    return this.element.tagName;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  constructor(e, s, i, n, r) {
    this.type = 1, this._$AH = c, this._$AN = void 0, this.element = e, this.name = s, this._$AM = n, this.options = r, i.length > 2 || i[0] !== "" || i[1] !== "" ? (this._$AH = Array(i.length - 1).fill(new String()), this.strings = i) : this._$AH = c;
  }
  _$AI(e, s = this, i, n) {
    const r = this.strings;
    let a = !1;
    if (r === void 0) e = J(this, e, s, 0), a = !se(e) || e !== this._$AH && e !== V, a && (this._$AH = e);
    else {
      const l = e;
      let d, u;
      for (e = r[0], d = 0; d < r.length - 1; d++) u = J(this, l[i + d], s, d), u === V && (u = this._$AH[d]), a ||= !se(u) || u !== this._$AH[d], u === c ? e = c : e !== c && (e += (u ?? "") + r[d + 1]), this._$AH[d] = u;
    }
    a && !n && this.j(e);
  }
  j(e) {
    e === c ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
  }
}
class _t extends be {
  constructor() {
    super(...arguments), this.type = 3;
  }
  j(e) {
    this.element[this.name] = e === c ? void 0 : e;
  }
}
class yt extends be {
  constructor() {
    super(...arguments), this.type = 4;
  }
  j(e) {
    this.element.toggleAttribute(this.name, !!e && e !== c);
  }
}
class wt extends be {
  constructor(e, s, i, n, r) {
    super(e, s, i, n, r), this.type = 5;
  }
  _$AI(e, s = this) {
    if ((e = J(this, e, s, 0) ?? c) === V) return;
    const i = this._$AH, n = e === c && i !== c || e.capture !== i.capture || e.once !== i.once || e.passive !== i.passive, r = e !== c && (i === c || n);
    n && this.element.removeEventListener(this.name, this, i), r && this.element.addEventListener(this.name, this, e), this._$AH = e;
  }
  handleEvent(e) {
    typeof this._$AH == "function" ? this._$AH.call(this.options?.host ?? this.element, e) : this._$AH.handleEvent(e);
  }
}
class kt {
  constructor(e, s, i) {
    this.element = e, this.type = 6, this._$AN = void 0, this._$AM = s, this.options = i;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  _$AI(e) {
    J(this, e);
  }
}
const At = Ae.litHtmlPolyfillSupport;
At?.(ie, ne), (Ae.litHtmlVersions ??= []).push("3.3.3");
const Et = (t, e, s) => {
  const i = s?.renderBefore ?? e;
  let n = i._$litPart$;
  if (n === void 0) {
    const r = s?.renderBefore ?? null;
    i._$litPart$ = n = new ne(e.insertBefore(te(), r), r, void 0, s ?? {});
  }
  return n._$AI(t), n;
};
const Se = globalThis;
class C extends F {
  constructor() {
    super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
  }
  createRenderRoot() {
    const e = super.createRenderRoot();
    return this.renderOptions.renderBefore ??= e.firstChild, e;
  }
  update(e) {
    const s = this.render();
    this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = Et(s, this.renderRoot, this.renderOptions);
  }
  connectedCallback() {
    super.connectedCallback(), this._$Do?.setConnected(!0);
  }
  disconnectedCallback() {
    super.disconnectedCallback(), this._$Do?.setConnected(!1);
  }
  render() {
    return V;
  }
}
C._$litElement$ = !0, C.finalized = !0, Se.litElementHydrateSupport?.({ LitElement: C });
const St = Se.litElementPolyfillSupport;
St?.({ LitElement: C });
(Se.litElementVersions ??= []).push("4.2.2");
const re = (t) => (e, s) => {
  s !== void 0 ? s.addInitializer(() => {
    customElements.define(t, e);
  }) : customElements.define(t, e);
};
const Ct = { attribute: !0, type: String, converter: me, reflect: !1, hasChanged: ke }, Nt = (t = Ct, e, s) => {
  const { kind: i, metadata: n } = s;
  let r = globalThis.litPropertyMetadata.get(n);
  if (r === void 0 && globalThis.litPropertyMetadata.set(n, r = /* @__PURE__ */ new Map()), i === "setter" && ((t = Object.create(t)).wrapped = !0), r.set(s.name, t), i === "accessor") {
    const { name: a } = s;
    return { set(l) {
      const d = e.get.call(this);
      e.set.call(this, l), this.requestUpdate(a, d, t, !0, l);
    }, init(l) {
      return l !== void 0 && this.C(a, void 0, t, l), l;
    } };
  }
  if (i === "setter") {
    const { name: a } = s;
    return function(l) {
      const d = this[a];
      e.call(this, l), this.requestUpdate(a, d, t, !0, l);
    };
  }
  throw Error("Unsupported decorator location: " + i);
};
function v(t) {
  return (e, s) => typeof s == "object" ? Nt(t, e, s) : ((i, n, r) => {
    const a = n.hasOwnProperty(r);
    return n.constructor.createProperty(r, i), a ? Object.getOwnPropertyDescriptor(n, r) : void 0;
  })(t, e, s);
}
function f(t) {
  return v({ ...t, state: !0, attribute: !1 });
}
const P = "ribbesteker/recipes/", w = {
  list: (t) => t.callWS({ type: P + "list" }),
  get: (t, e) => t.callWS({ type: P + "get", recipe_id: e }),
  validate: (t, e) => t.callWS({ type: P + "validate", recipe: e }),
  save: (t, e) => t.callWS({ type: P + "save", recipe: e }),
  delete: (t, e) => t.callWS({ type: P + "delete", recipe_id: e }),
  import: (t, e, s) => t.callWS({ type: P + "import", recipe: e, on_conflict: s }),
  export: (t, e) => t.callWS({ type: P + "export", recipe_id: e }),
  simulate: (t, e, s) => t.callWS({ type: P + "simulate", recipe: e, ...s ? { estimate: s } : {} })
};
function z(t) {
  return t && typeof t == "object" && "message" in t ? String(t.message) : String(t);
}
const Pt = "ribbesteker-recipe", Ot = 1, We = 210;
function ae(t) {
  return JSON.parse(JSON.stringify(t));
}
function Tt(t = "my_recipe") {
  return {
    format: Pt,
    schema_version: Ot,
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
function et(t) {
  return t.toLowerCase().normalize("NFKD").replace(/[̀-ͯ]/g, "").replace(/æ/g, "ae").replace(/ø/g, "o").replace(/å/g, "a").replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 64);
}
function ee(t, e) {
  const s = new Set(e), i = et(t) || "recipe";
  if (!s.has(i)) return i;
  for (let n = 2; ; n++) {
    const r = `_${n}`, a = i.slice(0, 64 - r.length) + r;
    if (!s.has(a)) return a;
  }
}
function tt(t, e) {
  const s = ae(t);
  return s.id = ee(`${t.id}_copy`, e), s.name = `${t.name} (copy)`, s;
}
function Fe(t) {
  const e = t.end ?? "time";
  return e === "confirm" ? "confirm" : typeof e == "object" ? "core" : "time";
}
function Ve(t, e) {
  const s = ae(t), i = s.duration_minutes ?? s.nominal_minutes ?? 60;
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
function Lt(t) {
  const e = t.oven ?? "keep";
  return e === "keep" || e === "off" ? e : "heat";
}
function Rt(t, e) {
  const s = ae(t);
  if (e === "heat") {
    const i = s.oven;
    s.oven = typeof i == "object" ? i : { temp: 180, mode: "fan" };
  } else
    s.oven = e;
  return s;
}
function ge(t) {
  return t.before_start !== void 0;
}
function Mt(t) {
  return { id: ee("phase", t), name: "New phase", oven: "keep", duration_minutes: 30 };
}
function jt(t, e, s) {
  const i = e + s;
  if (e < 0 || e >= t.length || i < 0 || i >= t.length) return t;
  const n = t.slice();
  return [n[e], n[i]] = [n[i], n[e]], n;
}
function st(t) {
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
function E(t, e, s) {
  const i = st(e), n = ae(t);
  let r = n;
  return i.forEach((a, l) => {
    if (l === i.length - 1) {
      (s === void 0 || s === "") && !Array.isArray(r) ? delete r[a] : r[a] = s;
      return;
    }
    (r[a] === null || typeof r[a] != "object") && (r[a] = typeof i[l + 1] == "number" ? [] : {}), r = r[a];
  }), n;
}
function xe(t) {
  if (t.trim() === "") return;
  const e = Number(t.replace(",", "."));
  return Number.isFinite(e) ? e : void 0;
}
function ue(t, e) {
  return t.filter((s) => s.path === e);
}
function it(t, e) {
  return t.filter(
    (s) => s.path === e || s.path.startsWith(e + ".") || s.path.startsWith(e + "[")
  );
}
function X(t) {
  return JSON.stringify(t, null, 2);
}
function nt(t) {
  try {
    const e = JSON.parse(t);
    return e === null || typeof e != "object" || Array.isArray(e) ? { error: "The JSON must be an object." } : { recipe: e };
  } catch (e) {
    return { error: e instanceof Error ? e.message : String(e) };
  }
}
function _e(t) {
  const e = Math.round(t), s = e < 0 ? "−" : "", i = Math.floor(Math.abs(e) / 60), n = Math.abs(e) % 60;
  return i && n ? `${s}${i} h ${n} min` : i ? `${s}${i} h` : `${s}${n} min`;
}
function he(t) {
  const e = Math.round(t), s = e < 0 ? "−" : "", i = Math.abs(e);
  return `${s}${Math.floor(i / 60)}:${String(i % 60).padStart(2, "0")}`;
}
function Je(t) {
  return t === void 0 || t === "keep" ? "keep" : t === "off" ? "off" : `${t.temp} °C ${t.mode === "fan" ? "fan" : "top and bottom"}`;
}
function Ut(t, e) {
  if (!t) return "Recipe";
  const s = st(t), i = [];
  for (let n = 0; n < s.length; n++) {
    const r = s[n], a = s[n + 1];
    if ((r === "phases" || r === "estimates") && typeof a == "number") {
      const l = e[r]?.[a], d = l?.name || l?.label || l?.id;
      i.push(`${r === "phases" ? "Phase" : "Estimate"} ${a + 1}${d ? ` (${d})` : ""}`), n++;
    } else typeof r == "number" ? i.push(`row ${r + 1}`) : i.push(r.replaceAll("_", " "));
  }
  return i.join(" › ");
}
function Ke(t) {
  const e = t.end ?? "time";
  return ge(t) && e === "time" ? `${t.before_start.lead_minutes} min before start` : e === "confirm" ? "when confirmed" : typeof e == "object" ? `core ≥ ${e.core_at_least} °C` : t.duration_minutes !== void 0 ? _e(t.duration_minutes) : "";
}
const oe = K`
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
function Ce(t, e, s) {
  const i = s.issues ?? [];
  return o`<label class="field ${i.length ? "invalid" : ""} ${s.wide ? "wide" : ""}">
    ${t} ${e}
    ${s.help ? o`<span class="help">${s.help}</span>` : c}
    ${i.map((n) => o`<span class="error">${n.message}</span>`)}
  </label>`;
}
function A(t, e, s, i = {}) {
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
  return Ce(t, n, i);
}
function $(t, e, s, i = {}) {
  const n = o`<input
    type="number"
    inputmode="decimal"
    .value=${e == null ? "" : String(e)}
    min=${i.min ?? c}
    max=${i.max ?? c}
    step=${i.step ?? "any"}
    ?disabled=${i.disabled}
    @change=${(r) => s(r.target.value)}
  />`;
  return Ce(i.unit ? `${t} (${i.unit})` : t, n, i);
}
function G(t, e, s, i, n = {}) {
  const r = o`<select
    ?disabled=${n.disabled}
    @change=${(a) => i(a.target.value)}
  >
    ${s.map(([a, l]) => o`<option value=${a} ?selected=${a === (e ?? "")}>${l}</option>`)}
  </select>`;
  return Ce(t, r, n);
}
function O(t, e, s, i = {}) {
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
      ${i.help ? o`<span class="help">${i.help}</span>` : c}
      ${n.map((r) => o`<span class="error">${r.message}</span>`)}
    </span>
  </label>`;
}
function k(t, e, s) {
  t.dispatchEvent(new CustomEvent(e, { detail: s, bubbles: !0, composed: !0 }));
}
function y(t, e, s = !1) {
  k(t, "rs-notice", { text: e, error: s });
}
function rt(t, e) {
  const s = new Blob([JSON.stringify(e, null, 2) + `
`], { type: "application/json" }), i = URL.createObjectURL(s), n = document.createElement("a");
  n.href = i, n.download = t, document.body.appendChild(n), n.click(), n.remove(), setTimeout(() => URL.revokeObjectURL(i), 1e3);
}
function Dt(t = ".json,application/json") {
  return new Promise((e) => {
    const s = document.createElement("input");
    s.type = "file", s.accept = t, s.addEventListener("change", async () => {
      const i = s.files?.[0];
      e(i ? { name: i.name, text: await i.text() } : null);
    }), s.addEventListener("cancel", () => e(null)), s.click();
  });
}
const L = {
  menu: "M3,6H21V8H3V6M3,11H21V13H3V11M3,16H21V18H3V16Z",
  back: "M20,11V13H8L13.5,18.5L12.08,19.92L4.16,12L12.08,4.08L13.5,5.5L8,11H20Z",
  up: "M7.41,15.41L12,10.83L16.59,15.41L18,14L12,8L6,14L7.41,15.41Z",
  down: "M7.41,8.58L12,13.17L16.59,8.58L18,10L12,16L6,10L7.41,8.58Z",
  close: "M19,6.41L17.59,5L12,10.59L6.41,5L5,6.41L10.59,12L5,17.59L6.41,19L12,13.41L17.59,19L19,17.59L13.41,12L19,6.41Z",
  expand: "M8.59,16.58L13.17,12L8.59,7.41L10,6L16,12L10,18L8.59,16.58Z"
};
function R(t, e = 20) {
  return o`<svg viewBox="0 0 24 24" width=${e} height=${e} aria-hidden="true">
    <path fill="currentColor" d=${t}></path>
  </svg>`;
}
var Ht = Object.defineProperty, zt = Object.getOwnPropertyDescriptor, U = (t, e, s, i) => {
  for (var n = i > 1 ? void 0 : i ? zt(e, s) : e, r = t.length - 1, a; r >= 0; r--)
    (a = t[r]) && (n = (i ? a(e, s, n) : a(n)) || n);
  return i && n && Ht(e, s, n), n;
};
let S = class extends C {
  constructor() {
    super(...arguments), this.index = 0, this.count = 1, this.issues = [], this.phaseIds = [], this.disabled = !1, this.expanded = !1, this.shown = /* @__PURE__ */ new Set();
  }
  change(t) {
    k(this, "phase-change", { index: this.index, phase: t });
  }
  set(t, e) {
    this.change(E(this.phase, t, e));
  }
  setNumber(t) {
    return (e) => this.set(t, xe(e));
  }
  /** Issues for a field, remembered as shown. */
  at(t) {
    const e = `phases[${this.index}]${t ? "." + t : ""}`;
    return this.shown.add(e), ue(this.issues, e);
  }
  render() {
    const t = this.phase, e = it(this.issues, `phases[${this.index}]`), s = ge(t) ? `Before the start · ${Ke(t)} · oven ${Je(t.oven)}` : `${Ke(t)} · oven ${Je(t.oven)}`;
    this.shown = /* @__PURE__ */ new Set();
    const i = this.expanded ? this.renderBody() : c, n = e.filter((r) => !this.shown.has(r.path));
    return o`<div class="card">
      <div class="head" @click=${() => {
      this.expanded = !this.expanded, k(this, "phase-toggle", { index: this.index, expanded: this.expanded });
    }}>
        <span class="chevron">${R(L.expand)}</span>
        <span class="number">${this.index + 1}.</span>
        <span class="title">
          <div class="name">
            ${t.name || t.id}
            ${t.starts_cook ? o`<span class="badge accent">Food goes in</span>` : c}
            ${t.action?.urgent ? o`<span class="badge">Urgent</span>` : c}
            ${e.length ? o`<span class="badge error">${e.length} to fix</span>` : c}
          </div>
          <div class="summary">${s}</div>
        </span>
        ${this.disabled ? c : o`<span class="row" @click=${(r) => r.stopPropagation()}>
              <button class="icon" title="Move up" ?disabled=${this.index === 0}
                @click=${() => k(this, "phase-move", { index: this.index, by: -1 })}>${R(L.up)}</button>
              <button class="icon" title="Move down" ?disabled=${this.index === this.count - 1}
                @click=${() => k(this, "phase-move", { index: this.index, by: 1 })}>${R(L.down)}</button>
              <button class="icon" title="Remove"
                @click=${() => k(this, "phase-remove", { index: this.index })}>${R(L.close)}</button>
            </span>`}
      </div>
      ${this.expanded ? o`<div class="body">
            ${n.length ? o`<div class="top-issues">${n.map(
      (r) => o`<div class="error">${r.path.replace(`phases[${this.index}]`, "") || "This phase"}: ${r.message}</div>`
    )}</div>` : c}
            <fieldset ?disabled=${this.disabled}>${i}</fieldset>
          </div>` : c}
    </div>`;
  }
  renderBody() {
    const t = this.phase, e = this.disabled, s = ge(t);
    return o`
      <div class="grid section">
        ${A("Id", t.id, (i) => this.set("id", i), {
      issues: this.at("id"),
      disabled: e,
      help: "Lower case letters, digits and _"
    })}
        ${A("Name", t.name, (i) => this.set("name", i), { issues: this.at("name"), disabled: e })}
      </div>

      <h3>When</h3>
      <div class="grid">
        ${O("Before the start (preparation)", s, (i) => {
      let n = E(t, "before_start", i ? { lead_minutes: 15 } : void 0);
      i ? n = E(n, "duration_minutes", void 0) : n = E(n, "starts_cook", void 0), this.change(n);
    }, {
      issues: this.at("before_start"),
      disabled: e,
      help: "Planned back from the start time, e.g. take the meat out of the fridge."
    })}
        ${s ? o`
              ${$(
      "Starts before the start time",
      t.before_start?.lead_minutes,
      this.setNumber("before_start.lead_minutes"),
      { issues: this.at("before_start.lead_minutes"), disabled: e, unit: "min", min: 0 }
    )}
              ${O("Confirming it means the food is in", t.starts_cook, (i) => {
      let n = E(t, "starts_cook", i ? !0 : void 0);
      i && Fe(n) !== "confirm" && (n = Ve(n, "confirm")), this.change(n);
    }, {
      issues: this.at("starts_cook"),
      disabled: e,
      help: "Exactly one: the last phase before the start. The cook clock starts when it is confirmed."
    })}
            ` : c}
      </div>

      <h3>Oven</h3>
      <div class="grid">
        ${G(
      "Oven",
      Lt(t),
      [["keep", "Keep as it is"], ["off", "Off"], ["heat", "Heat"]],
      (i) => this.change(Rt(t, i)),
      { issues: this.at("oven"), disabled: e }
    )}
        ${typeof t.oven == "object" ? o`
              ${$(
      "Temperature",
      t.oven.temp,
      this.setNumber("oven.temp"),
      {
        issues: this.at("oven.temp"),
        disabled: e,
        unit: "°C",
        min: 30,
        max: We,
        step: 5,
        help: `At most ${We} °C. Never grill: the user turns the grill on.`
      }
    )}
              ${G(
      "Heat",
      t.oven.mode,
      [["conventional", "Top and bottom heat"], ["fan", "Fan"]],
      (i) => this.set("oven.mode", i),
      { issues: this.at("oven.mode"), disabled: e }
    )}
            ` : c}
      </div>

      ${s && !t.starts_cook ? c : this.renderEnd()}

      <h3>Action for the user</h3>
      <div class="grid">
        ${O(
      "Ask the user to do something",
      t.action !== void 0,
      (i) => this.set("action", i ? { text: "", needs_confirm: !1 } : void 0),
      { issues: this.at("action"), disabled: e }
    )}
        ${t.action ? o`
              ${A(
      "What to do",
      t.action.text,
      (i) => this.set("action.text", i),
      { issues: this.at("action.text"), disabled: e, multiline: !0, wide: !0 }
    )}
              ${O(
      "Needs Done",
      t.action.needs_confirm,
      (i) => this.set("action.needs_confirm", i),
      { issues: this.at("action.needs_confirm"), disabled: e, help: "Reminds until the user presses Done." }
    )}
              ${$(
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
              ${O(
      "Urgent",
      t.action.urgent,
      (i) => this.set("action.urgent", i ? !0 : void 0),
      { issues: this.at("action.urgent"), disabled: e, help: "Time-critical, e.g. the grill." }
    )}
            ` : c}
      </div>

      ${s ? c : this.renderCoreRules()}
    `;
  }
  renderEnd() {
    const t = this.phase, e = this.disabled, s = Fe(t), i = typeof t.end == "object" ? t.end : void 0, n = t.starts_cook ? [["confirm", "When the user confirms"]] : [["time", "After a set time"], ["confirm", "When the user confirms"], ["core", "When the core reaches a temperature"]];
    return o`
      <h3>Ends</h3>
      <div class="grid">
        ${G(
      "Ends",
      s,
      n,
      (r) => this.change(Ve(t, r)),
      { issues: this.at("end"), disabled: e }
    )}
        ${s === "time" ? $(
      "Length",
      t.duration_minutes,
      this.setNumber("duration_minutes"),
      { issues: this.at("duration_minutes"), disabled: e, unit: "min", min: 1 }
    ) : $(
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
              ${$(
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
              ${G(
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
            ` : c}
        ${s === "core" && i ? o`
              ${$(
      "Core at least",
      i.core_at_least,
      this.setNumber("end.core_at_least"),
      { issues: this.at("end.core_at_least"), disabled: e, unit: "°C", step: 0.5 }
    )}
              ${$(
      "Not before",
      i.min_minutes,
      this.setNumber("end.min_minutes"),
      { issues: this.at("end.min_minutes"), disabled: e, unit: "min", min: 0 }
    )}
              ${$(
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
            ` : c}
      </div>
    `;
  }
  renderCoreRules() {
    const t = this.phase, e = this.disabled, s = t.checkpoint, i = this.phaseIds.filter((n) => n !== t.id);
    return o`
      <h3>Core temperature</h3>
      <div class="grid">
        ${$(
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
        ${O(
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
        ${s ? this.renderCheckpoint(s, i) : c}
        ${O(
      "Exit guard: extend while the core is low",
      t.exit_guard !== void 0,
      (n) => this.set("exit_guard", n ? { min_core: 80, extend_minutes: 15, max_extension_minutes: 60 } : void 0),
      { issues: this.at("exit_guard"), disabled: e, wide: !0 }
    )}
        ${t.exit_guard ? o`
              ${$(
      "Core at least",
      t.exit_guard.min_core,
      this.setNumber("exit_guard.min_core"),
      { issues: this.at("exit_guard.min_core"), disabled: e, unit: "°C", step: 0.5 }
    )}
              ${$(
      "Extend by",
      t.exit_guard.extend_minutes,
      this.setNumber("exit_guard.extend_minutes"),
      { issues: this.at("exit_guard.extend_minutes"), disabled: e, unit: "min", min: 1 }
    )}
              ${$(
      "At most",
      t.exit_guard.max_extension_minutes,
      this.setNumber("exit_guard.max_extension_minutes"),
      { issues: this.at("exit_guard.max_extension_minutes"), disabled: e, unit: "min", min: 1 }
    )}
            ` : c}
        ${O(
      "Warn at the end if the core is low",
      t.exit_warning !== void 0,
      (n) => this.set("exit_warning", n ? { core_below: 90 } : void 0),
      { issues: this.at("exit_warning"), disabled: e, wide: !0 }
    )}
        ${t.exit_warning ? $(
      "Warn below",
      t.exit_warning.core_below,
      this.setNumber("exit_warning.core_below"),
      { issues: this.at("exit_warning.core_below"), disabled: e, unit: "°C", step: 0.5 }
    ) : c}
      </div>
    `;
  }
  renderCheckpoint(t, e) {
    const s = this.disabled, i = t.table ?? [], n = (r, a) => (l) => this.set(`checkpoint.table[${r}][${a}]`, xe(l) ?? 0);
    return o`
      ${G(
      "Sets the length of",
      t.sets_duration_of,
      [["", "—"], ...e.map((r) => [r, r])],
      (r) => this.set("checkpoint.sets_duration_of", r),
      { issues: this.at("checkpoint.sets_duration_of"), disabled: s }
    )}
      ${$(
      "Round to",
      t.round_minutes,
      this.setNumber("checkpoint.round_minutes"),
      { issues: this.at("checkpoint.round_minutes"), disabled: s, unit: "min", min: 0 }
    )}
      ${$(
      "Shortest",
      t.min_minutes,
      this.setNumber("checkpoint.min_minutes"),
      { issues: this.at("checkpoint.min_minutes"), disabled: s, unit: "min", min: 1 }
    )}
      ${$(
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
          ${$(
      "Core",
      r[0],
      n(a, 0),
      { issues: this.at(`checkpoint.table[${a}]`), disabled: s, unit: "°C", step: 0.5 }
    )}
          ${$("Length", r[1], n(a, 1), { disabled: s, unit: "min", min: 1 })}
          <button class="icon" title="Remove point" ?disabled=${s || i.length <= 2}
            @click=${() => this.set("checkpoint.table", i.filter((l, d) => d !== a))}>${R(L.close)}</button>
        </div>`)}
        <button ?disabled=${s} @click=${() => {
      const r = i[i.length - 1] ?? [60, 240];
      this.set("checkpoint.table", [...i, [r[0] + 10, Math.max(1, r[1] - 30)]]);
    }}>Add point</button>
      </div>
    `;
  }
};
S.styles = [
  oe,
  K`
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
U([
  v({ attribute: !1 })
], S.prototype, "phase", 2);
U([
  v({ type: Number })
], S.prototype, "index", 2);
U([
  v({ type: Number })
], S.prototype, "count", 2);
U([
  v({ attribute: !1 })
], S.prototype, "issues", 2);
U([
  v({ attribute: !1 })
], S.prototype, "phaseIds", 2);
U([
  v({ type: Boolean })
], S.prototype, "disabled", 2);
U([
  v({ type: Boolean, reflect: !0 })
], S.prototype, "expanded", 2);
S = U([
  re("rs-phase-form")
], S);
var It = Object.defineProperty, Bt = Object.getOwnPropertyDescriptor, B = (t, e, s, i) => {
  for (var n = i > 1 ? void 0 : i ? Bt(e, s) : e, r = t.length - 1, a; r >= 0; r--)
    (a = t[r]) && (n = (i ? a(e, s, n) : a(n)) || n);
  return i && n && It(e, s, n), n;
};
const Wt = 600;
let N = class extends C {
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
    }, Wt));
  }
  async run(t) {
    const e = ++this.generation;
    this.lastRun = t;
    const s = this.recipe, i = s.estimates?.length ? s.estimates.map((a) => ({ key: a.id, label: a.label })) : [{ key: "", label: "Simulated cook" }];
    this.running = !0;
    const n = [];
    for (const a of i) {
      try {
        n.push({ ...a, result: await w.simulate(this.hass, s, a.key || void 0) });
      } catch (l) {
        n.push({ ...a, error: z(l) });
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
          ${this.running ? o`<span class="muted">Updating…</span>` : c}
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
            <td class="num">${e.result ? he(e.result.total_minutes) : "—"}</td>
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
                  <td class="num">${he(e.start_minutes)}</td>
                  <td class="num">${e.end_minutes !== null ? he(e.end_minutes) : "—"}</td>
                  <td class="num">${e.end_minutes !== null ? _e(e.end_minutes - e.start_minutes) : "—"}</td>
                </tr>`)}
              </table>
            </div>` : c}
    `;
  }
  durations(t) {
    const e = Object.entries(t.durations);
    if (!e.length) return "—";
    const s = (i) => this.recipe.phases.find((n) => n.id === i)?.name ?? i;
    return e.map(([i, n]) => `${s(i)}: ${_e(n)}`).join(", ");
  }
  chart(t) {
    const l = this.runs.filter((h) => h.result).map((h) => h), d = Math.max(60, ...l.map((h) => h.result.total_minutes)), u = Math.max(100, ...l.flatMap((h) => h.result.curve.points.map((le) => Math.max(le[1], le[2])))), m = Math.ceil(u / 50) * 50, p = (h) => 44 + h / d * 744, x = (h) => 12 + (1 - h / m) * 260, _ = (h, le) => h.map((Oe, at) => `${at ? "L" : "M"}${p(Oe[0]).toFixed(1)},${x(Oe[le]).toFixed(1)}`).join(" "), W = d > 720 ? 120 : 60, Ne = [];
    for (let h = 0; h <= d; h += W) Ne.push(h);
    const Pe = [];
    for (let h = 0; h <= m; h += 50) Pe.push(h);
    const de = t.result;
    return o`
      <svg class="chart" viewBox="0 0 ${800} ${300}" role="img" aria-label="Simulated core and oven temperature">
        ${Pe.map((h) => ce`
          <line x1=${44} x2=${788} y1=${x(h)} y2=${x(h)} stroke="var(--divider-color, #ddd)" stroke-width="1" />
          <text x=${38} y=${x(h) + 4} text-anchor="end" font-size="11" fill="var(--secondary-text-color)">${h}°</text>`)}
        ${Ne.map((h) => ce`
          <text x=${p(h)} y=${292} text-anchor="middle" font-size="11" fill="var(--secondary-text-color)">${he(h)}</text>`)}
        ${de.timeline.map((h) => ce`
          <line x1=${p(h.start_minutes)} x2=${p(h.start_minutes)} y1=${12} y2=${272}
            stroke="var(--divider-color, #ccc)" stroke-dasharray="3 4" />`)}
        <path d=${_(de.curve.points, 2)} fill="none" stroke="var(--warning-color, #ff9800)" stroke-width="1.5" opacity="0.8" />
        ${l.filter((h) => h !== t).map((h) => ce`
          <path d=${_(h.result.curve.points, 1)} fill="none" stroke="var(--primary-color, #03a9f4)"
            stroke-width="1.5" opacity="0.35" />`)}
        <path d=${_(de.curve.points, 1)} fill="none" stroke="var(--primary-color, #03a9f4)" stroke-width="2.5" />
      </svg>
      <div class="legend">
        <span><span class="swatch" style="background: var(--primary-color, #03a9f4)"></span>Core: ${t.label}</span>
        ${l.length > 1 ? o`<span><span class="swatch" style="background: var(--primary-color, #03a9f4); opacity: 0.35"></span>Other estimates</span>` : c}
        <span><span class="swatch" style="background: var(--warning-color, #ff9800)"></span>Oven${de.curve.points.some((h) => h[2] > 210) ? " (above 210 °C: the grill you turn on)" : ""}</span>
        <span>Dashed: phase starts</span>
      </div>
    `;
  }
};
N.styles = [
  oe,
  K`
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
B([
  v({ attribute: !1 })
], N.prototype, "hass", 2);
B([
  v({ attribute: !1 })
], N.prototype, "recipe", 2);
B([
  v({ type: Boolean })
], N.prototype, "valid", 2);
B([
  f()
], N.prototype, "runs", 2);
B([
  f()
], N.prototype, "selected", 2);
B([
  f()
], N.prototype, "running", 2);
N = B([
  re("rs-recipe-preview")
], N);
var Ft = Object.defineProperty, Vt = Object.getOwnPropertyDescriptor, g = (t, e, s, i) => {
  for (var n = i > 1 ? void 0 : i ? Vt(e, s) : e, r = t.length - 1, a; r >= 0; r--)
    (a = t[r]) && (n = (i ? a(e, s, n) : a(n)) || n);
  return i && n && Ft(e, s, n), n;
};
const Jt = 250;
let b = class extends C {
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
      if (this.taken = (await w.list(this.hass)).recipes.map((t) => t.id), this.recipeId) {
        const { recipe: t, builtin: e, in_use: s } = await w.get(this.hass, this.recipeId);
        this.builtin = e, this.inUse = s, this.isNew = !1, this.open(t, X(t));
      } else {
        const t = Tt(ee("my_recipe", this.taken));
        this.isNew = !0, this.idFollowsName = !0, this.open(t, "");
      }
    } catch (t) {
      this.loadError = z(t);
    }
  }
  open(t, e) {
    this.draft = t, this.saved = e, this.jsonText = X(t), this.jsonError = void 0, this.expanded = /* @__PURE__ */ new Set(), this.scheduleValidate();
  }
  get dirty() {
    return this.draft !== void 0 && X(this.draft) !== this.saved;
  }
  get readOnly() {
    return this.builtin;
  }
  // ----- changes -----------------------------------------------------------------
  edit(t, e = !1) {
    this.draft = t, e || (this.jsonText = X(t), this.jsonError = void 0), this.scheduleValidate();
  }
  set(t, e) {
    this.draft && this.edit(E(this.draft, t, e));
  }
  setPhases(t) {
    this.draft && this.edit({ ...this.draft, phases: t });
  }
  scheduleValidate() {
    window.clearTimeout(this.validateTimer), this.validateTimer = window.setTimeout(() => {
      this.validate();
    }, Jt);
  }
  async validate() {
    if (!this.draft) return;
    const t = ++this.validateRun;
    try {
      const e = await w.validate(this.hass, this.draft);
      if (t !== this.validateRun) return;
      this.issues = e.issues, this.validated = !0;
    } catch (e) {
      t === this.validateRun && y(this, z(e), !0);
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
    }) || k(this, "close-editor");
  }
  async save() {
    const t = this.draft;
    if (!(!t || !this.valid || this.readOnly)) {
      if (this.isNew && this.taken.includes(t.id)) {
        y(this, `There is already a recipe with the id ${t.id}. Pick another id.`, !0);
        return;
      }
      this.busy = !0;
      try {
        await w.save(this.hass, t), this.saved = X(t), this.isNew && (this.taken = [...this.taken, t.id]), this.isNew = !1, this.recipeId = t.id, y(this, `Saved ${t.name}`);
      } catch (e) {
        y(this, z(e), !0);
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
    const t = tt(this.draft, this.taken);
    this.idFollowsName = !1, this.builtin = !1, this.inUse = !1, this.isNew = !0, this.recipeId = null, this.open(t, ""), y(this, "This is an unsaved copy. Change what you like and save.");
  }
  exportDraft() {
    this.draft && rt(`${this.draft.id}.json`, this.draft);
  }
  async delete() {
    const t = this.draft;
    if (!t || this.readOnly) return;
    if (this.isNew) {
      k(this, "close-editor");
      return;
    }
    if (await this.ask({
      title: "Delete recipe?",
      text: `"${t.name}" will be deleted. This cannot be undone.` + (this.inUse ? `

The running cook has its own copy and is not affected.` : ""),
      choices: [{ label: "Delete", value: !0, kind: "danger" }]
    }))
      try {
        await w.delete(this.hass, t.id), y(this, `Deleted ${t.name}`), k(this, "close-editor");
      } catch (s) {
        y(this, z(s), !0);
      }
  }
  onJsonInput(t) {
    this.jsonText = t;
    const e = nt(t);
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
        <div><button @click=${() => k(this, "close-editor")}>Back</button></div></div>`;
    const t = this.draft;
    if (!t) return o`<div class="muted">Loading…</div>`;
    const e = this.readOnly;
    return o`
      <div class="row top">
        <button class="icon" title="Back to the recipes" @click=${() => this.close()}>${R(L.back, 24)}</button>
        <h2>${t.name || t.id}</h2>
        ${this.builtin ? o`<span class="badge">Built in</span>` : c}
        ${this.inUse ? o`<span class="badge accent">In use</span>` : c}
        ${this.isNew ? o`<span class="badge">New</span>` : this.dirty && !e ? o`<span class="badge">Unsaved</span>` : c}
      </div>
      <div class="row actions">
        <button @click=${() => this.duplicate()}>Duplicate</button>
        <button @click=${() => this.exportDraft()}>Export</button>
        ${e ? c : o`<button class="danger" @click=${() => this.delete()}>${this.isNew ? "Discard" : "Delete"}</button>`}
        ${e ? c : o`<button class="primary" ?disabled=${!this.valid || !this.dirty || this.busy} @click=${() => this.save()}>
              Save
            </button>`}
      </div>
      ${e ? o`<div class="note">Built-in recipes are read-only. <b>Duplicate</b> to make your own copy to change.</div>` : c}
      ${this.inUse && !e ? o`<div class="note">The running cook uses its own copy of this recipe. Changes apply to the next cook.</div>` : c}
      <div class="tabs" role="tablist">
        ${["form", "json", "preview"].map(
      (s) => o`<button role="tab" class=${this.tab === s ? "active" : ""} @click=${() => this.tab = s}>
            ${s === "form" ? "Recipe" : s === "json" ? "JSON" : "Preview"}
          </button>`
    )}
      </div>
      ${this.renderStatus()}
      ${this.tab === "form" ? this.renderForm(t, e) : c}
      ${this.tab === "json" ? this.renderJson(e) : c}
      ${this.tab === "preview" ? o`<rs-recipe-preview .hass=${this.hass} .recipe=${t} .valid=${this.valid}></rs-recipe-preview>` : c}
    `;
  }
  renderStatus() {
    return this.jsonError ? o`<div class="status error">The JSON does not parse: ${this.jsonError}</div>` : this.validated ? this.issues.length ? o`<div class="card issues">
      <b>${this.issues.length} ${this.issues.length === 1 ? "thing" : "things"} to fix before saving</b>
      <ul>
        ${this.issues.map((t) => o`<li><b>${Ut(t.path, this.draft)}</b>: ${t.message}</li>`)}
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
    const s = (r) => ue(this.issues, r), i = t.estimates ?? [], n = t.phases.map((r) => r.id);
    return o`
      <div class="card">
        <div class="grid">
          ${A("Name", t.name, (r) => {
      let a = E(t, "name", r);
      this.isNew && this.idFollowsName && (a = E(a, "id", ee(et(r) || "recipe", this.taken))), this.edit(a);
    }, { issues: s("name"), disabled: e })}
          ${A("Id", t.id, (r) => {
      this.idFollowsName = !1, this.set("id", r);
    }, {
      issues: [
        ...s("id"),
        ...this.isNew && this.taken.includes(t.id) ? [{ path: "id", message: "Already in use" }] : []
      ],
      disabled: e || !this.isNew,
      help: this.isNew ? "Lower case letters, digits and _. Cannot be changed later." : "The id cannot be changed. Duplicate to get a new one."
    })}
          ${A("Language", t.language, (r) => this.set("language", r), {
      issues: s("language"),
      disabled: e,
      help: "Of the texts, e.g. en or nb."
    })}
          ${A("Source", t.source_url, (r) => this.set("source_url", r), {
      issues: s("source_url"),
      disabled: e,
      help: "A link to the original recipe."
    })}
          ${A("Description", t.description, (r) => this.set("description", r), {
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
        ${it(this.issues, "estimates").filter((r) => r.path === "estimates").map((r) => o`<div class="error">${r.message}</div>`)}
        ${s("default_estimate").map((r) => o`<div class="error">${r.message}</div>`)}
        ${i.map((r, a) => this.renderEstimate(t, r, a, e))}
        ${e ? c : o`<button @click=${() => {
      const r = { id: ee("estimate", i.map((a) => a.id)), label: "New estimate", assumed_checkpoint_core: 70 };
      this.set("estimates", [...i, r]);
    }}>Add estimate</button>`}
      </div>

      <h3>Phases</h3>
      ${ue(this.issues, "phases").map((r) => o`<div class="error">${r.message}</div>`)}
      ${t.phases.map(
      (r, a) => o`<rs-phase-form
          .phase=${r}
          .index=${a}
          .count=${t.phases.length}
          .issues=${this.issues}
          .phaseIds=${n}
          .disabled=${e}
          .expanded=${this.expanded.has(a)}
          @phase-toggle=${(l) => {
        const d = new Set(this.expanded);
        l.detail.expanded ? d.add(l.detail.index) : d.delete(l.detail.index), this.expanded = d;
      }}
          @phase-change=${(l) => {
        const d = t.phases.slice();
        d[l.detail.index] = l.detail.phase, this.setPhases(d);
      }}
          @phase-move=${(l) => {
        const { index: d, by: u } = l.detail;
        this.setPhases(jt(t.phases, d, u));
        const m = new Set(this.expanded), p = m.has(d), x = m.has(d + u);
        m.delete(d), m.delete(d + u), p && m.add(d + u), x && m.add(d), this.expanded = m;
      }}
          @phase-remove=${(l) => this.removePhase(l.detail.index)}
        ></rs-phase-form>`
    )}
      ${e ? c : o`<button @click=${() => {
      const r = t.phases.slice(), a = Math.max(0, r.length - 1);
      r.splice(a, 0, Mt(n)), this.setPhases(r), this.expanded = /* @__PURE__ */ new Set([a]);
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
    const n = (a) => ue(this.issues, `estimates[${s}].${a}`), r = (t.default_estimate ?? t.estimates?.[0]?.id) === e.id;
    return o`<div class="estimate">
      ${A("Id", e.id, (a) => this.set(`estimates[${s}].id`, a), { issues: n("id"), disabled: i })}
      ${A("Label", e.label, (a) => this.set(`estimates[${s}].label`, a), { issues: n("label"), disabled: i })}
      ${$(
      "Core at checkpoint",
      e.assumed_checkpoint_core,
      (a) => this.set(`estimates[${s}].assumed_checkpoint_core`, xe(a)),
      { issues: n("assumed_checkpoint_core"), disabled: i, unit: "°C", step: 0.5 }
    )}
      <label class="default">
        <input type="radio" name="default" .checked=${r} ?disabled=${i}
          @change=${() => this.set("default_estimate", e.id)} />
        Default
      </label>
      ${i ? o`<span></span>` : o`<button class="icon" title="Remove estimate" @click=${() => {
      const a = ae(t.estimates ?? []).filter((d, u) => u !== s);
      let l = E(t, "estimates", a.length ? a : void 0);
      t.default_estimate === e.id && (l = E(l, "default_estimate", void 0)), this.edit(l);
    }}>${R(L.close)}</button>`}
    </div>`;
  }
};
b.styles = [
  oe,
  K`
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
g([
  v({ attribute: !1 })
], b.prototype, "hass", 2);
g([
  v({ attribute: !1 })
], b.prototype, "ask", 2);
g([
  v({ attribute: !1 })
], b.prototype, "recipeId", 2);
g([
  v({ type: Boolean })
], b.prototype, "narrow", 2);
g([
  f()
], b.prototype, "draft", 2);
g([
  f()
], b.prototype, "saved", 2);
g([
  f()
], b.prototype, "isNew", 2);
g([
  f()
], b.prototype, "builtin", 2);
g([
  f()
], b.prototype, "inUse", 2);
g([
  f()
], b.prototype, "issues", 2);
g([
  f()
], b.prototype, "validated", 2);
g([
  f()
], b.prototype, "tab", 2);
g([
  f()
], b.prototype, "jsonText", 2);
g([
  f()
], b.prototype, "jsonError", 2);
g([
  f()
], b.prototype, "busy", 2);
g([
  f()
], b.prototype, "loadError", 2);
g([
  f()
], b.prototype, "expanded", 2);
b = g([
  re("rs-recipe-editor")
], b);
var Kt = Object.defineProperty, Zt = Object.getOwnPropertyDescriptor, Z = (t, e, s, i) => {
  for (var n = i > 1 ? void 0 : i ? Zt(e, s) : e, r = t.length - 1, a; r >= 0; r--)
    (a = t[r]) && (n = (i ? a(e, s, n) : a(n)) || n);
  return i && n && Kt(e, s, n), n;
};
let M = class extends C {
  constructor() {
    super(...arguments), this.busy = !1;
  }
  connectedCallback() {
    super.connectedCallback(), this.load();
  }
  async load() {
    try {
      this.recipes = (await w.list(this.hass)).recipes, this.error = void 0;
    } catch (t) {
      this.error = z(t);
    }
  }
  open(t) {
    k(this, "open-recipe", { id: t });
  }
  async run(t) {
    this.busy = !0;
    try {
      await t();
    } catch (e) {
      y(this, z(e), !0);
    } finally {
      this.busy = !1, await this.load();
    }
  }
  duplicate(t) {
    return this.run(async () => {
      const { recipe: e } = await w.get(this.hass, t.id), s = tt(e, this.recipes?.map((n) => n.id) ?? []), { recipe_id: i } = await w.save(this.hass, s);
      y(this, `Saved a copy: ${s.name}`), this.open(i);
    });
  }
  export(t) {
    return this.run(async () => {
      const { filename: e, recipe: s } = await w.export(this.hass, t.id);
      rt(e, s);
    });
  }
  async delete(t) {
    await this.ask({
      title: "Delete recipe?",
      text: `"${t.name}" will be deleted. This cannot be undone; export it first if you may want it back.` + (t.in_use ? `

The running cook has its own copy and is not affected.` : ""),
      choices: [{ label: "Delete", value: !0, kind: "danger" }]
    }) && await this.run(async () => {
      await w.delete(this.hass, t.id), y(this, `Deleted ${t.name}`);
    });
  }
  async import() {
    const t = await Dt();
    if (!t) return;
    const e = nt(t.text);
    if ("error" in e) {
      y(this, `${t.name} is not valid JSON: ${e.error}`, !0);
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
      const { recipe_id: r } = await w.import(this.hass, s, n);
      y(this, `Imported ${s.name ?? r}`);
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
          ${t.in_use ? o`<span class="badge accent">In use</span>` : c}
          ${t.language ? o`<span class="badge">${t.language}</span>` : c}
        </div>
        <code>${t.id}</code>
        ${t.description ? o`<div class="description">${t.description}</div>` : c}
      </div>
      <div class="actions">
        <button ?disabled=${this.busy} @click=${() => this.open(t.id)}>${t.builtin ? "View" : "Edit"}</button>
        <button ?disabled=${this.busy} @click=${() => this.duplicate(t)}>Duplicate</button>
        <button ?disabled=${this.busy} @click=${() => this.export(t)}>Export</button>
        ${t.builtin ? c : o`<button class="danger" ?disabled=${this.busy} @click=${() => this.delete(t)}>Delete</button>`}
      </div>
    </div>`;
  }
};
M.styles = [
  oe,
  K`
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
Z([
  v({ attribute: !1 })
], M.prototype, "hass", 2);
Z([
  v({ attribute: !1 })
], M.prototype, "ask", 2);
Z([
  f()
], M.prototype, "recipes", 2);
Z([
  f()
], M.prototype, "error", 2);
Z([
  f()
], M.prototype, "busy", 2);
M = Z([
  re("rs-recipe-list")
], M);
var qt = Object.defineProperty, Yt = Object.getOwnPropertyDescriptor, q = (t, e, s, i) => {
  for (var n = i > 1 ? void 0 : i ? Yt(e, s) : e, r = t.length - 1, a; r >= 0; r--)
    (a = t[r]) && (n = (i ? a(e, s, n) : a(n)) || n);
  return i && n && qt(e, s, n), n;
};
let j = class extends C {
  constructor() {
    super(...arguments), this.narrow = !1, this.view = { name: "list" }, this.onNotice = (t) => {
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
        ${this.narrow ? o`<button class="icon" title="Menu" @click=${() => k(this, "hass-toggle-menu")}>
              ${R(L.menu, 24)}
            </button>` : c}
        <span class="title">Ribbesteker</span>
      </header>
      <main>
        ${this.view.name === "list" ? o`<rs-recipe-list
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
      ${this.notice ? o`<div class="notice ${this.notice.error ? "error" : ""}" role="status">${this.notice.text}</div>` : c}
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
          </div>` : c}
    ` : c;
  }
};
j.styles = [
  oe,
  K`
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
q([
  v({ attribute: !1 })
], j.prototype, "hass", 2);
q([
  v({ type: Boolean })
], j.prototype, "narrow", 2);
q([
  f()
], j.prototype, "view", 2);
q([
  f()
], j.prototype, "notice", 2);
q([
  f()
], j.prototype, "dialog", 2);
j = q([
  re("ribbesteker-panel")
], j);
export {
  j as RibbestekerPanel
};
