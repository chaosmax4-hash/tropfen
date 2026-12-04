/**
 * @name Tropfen
 * @author Tropfen
 * @description Tropfen-Verschlüsselung in Discord: Nachrichten und Dateien mit S1/S2/S3 (kompatibel zur Tropfen-App 3.9), Personen-Schlüsselbunde. 🔒 in der Chat-Leiste – Rechtsklick für Einstellungen.
 * @version 1.4.2
 */

var __TropfenBD = (() => {
  var __create = Object.create;
  var __defProp = Object.defineProperty;
  var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
  var __getOwnPropNames = Object.getOwnPropertyNames;
  var __getProtoOf = Object.getPrototypeOf;
  var __hasOwnProp = Object.prototype.hasOwnProperty;
  var __commonJS = (cb, mod) => function __require() {
    try {
      return mod || (0, cb[__getOwnPropNames(cb)[0]])((mod = { exports: {} }).exports, mod), mod.exports;
    } catch (e) {
      throw mod = 0, e;
    }
  };
  var __export = (target2, all) => {
    for (var name in all)
      __defProp(target2, name, { get: all[name], enumerable: true });
  };
  var __copyProps = (to, from, except, desc) => {
    if (from && typeof from === "object" || typeof from === "function") {
      for (let key3 of __getOwnPropNames(from))
        if (!__hasOwnProp.call(to, key3) && key3 !== except)
          __defProp(to, key3, { get: () => from[key3], enumerable: !(desc = __getOwnPropDesc(from, key3)) || desc.enumerable });
    }
    return to;
  };
  var __toESM = (mod, isNodeMode, target2) => (target2 = mod != null ? __create(__getProtoOf(mod)) : {}, __copyProps(
    // If the importer is in node compatibility mode or this is not an ESM
    // file that has been converted to a CommonJS file using a Babel-
    // compatible transform (i.e. "__esModule" has not been set), then set
    // "default" to the CommonJS "module.exports" for node compatibility.
    isNodeMode || !mod || !mod.__esModule ? __defProp(target2, "default", { value: mod, enumerable: true }) : target2,
    mod
  ));
  var __toCommonJS = (mod) => __copyProps(__defProp({}, "__esModule", { value: true }), mod);

  // ../../../../../opt/npm-tools/node_modules/pako/lib/utils/common.js
  var require_common = __commonJS({
    "../../../../../opt/npm-tools/node_modules/pako/lib/utils/common.js"(exports) {
      "use strict";
      var TYPED_OK = typeof Uint8Array !== "undefined" && typeof Uint16Array !== "undefined" && typeof Int32Array !== "undefined";
      function _has(obj, key3) {
        return Object.prototype.hasOwnProperty.call(obj, key3);
      }
      exports.assign = function(obj) {
        var sources = Array.prototype.slice.call(arguments, 1);
        while (sources.length) {
          var source = sources.shift();
          if (!source) {
            continue;
          }
          if (typeof source !== "object") {
            throw new TypeError(source + "must be non-object");
          }
          for (var p in source) {
            if (_has(source, p)) {
              obj[p] = source[p];
            }
          }
        }
        return obj;
      };
      exports.shrinkBuf = function(buf, size) {
        if (buf.length === size) {
          return buf;
        }
        if (buf.subarray) {
          return buf.subarray(0, size);
        }
        buf.length = size;
        return buf;
      };
      var fnTyped = {
        arraySet: function(dest, src, src_offs, len, dest_offs) {
          if (src.subarray && dest.subarray) {
            dest.set(src.subarray(src_offs, src_offs + len), dest_offs);
            return;
          }
          for (var i = 0; i < len; i++) {
            dest[dest_offs + i] = src[src_offs + i];
          }
        },
        // Join array of chunks to single array.
        flattenChunks: function(chunks) {
          var i, l, len, pos, chunk, result;
          len = 0;
          for (i = 0, l = chunks.length; i < l; i++) {
            len += chunks[i].length;
          }
          result = new Uint8Array(len);
          pos = 0;
          for (i = 0, l = chunks.length; i < l; i++) {
            chunk = chunks[i];
            result.set(chunk, pos);
            pos += chunk.length;
          }
          return result;
        }
      };
      var fnUntyped = {
        arraySet: function(dest, src, src_offs, len, dest_offs) {
          for (var i = 0; i < len; i++) {
            dest[dest_offs + i] = src[src_offs + i];
          }
        },
        // Join array of chunks to single array.
        flattenChunks: function(chunks) {
          return [].concat.apply([], chunks);
        }
      };
      exports.setTyped = function(on) {
        if (on) {
          exports.Buf8 = Uint8Array;
          exports.Buf16 = Uint16Array;
          exports.Buf32 = Int32Array;
          exports.assign(exports, fnTyped);
        } else {
          exports.Buf8 = Array;
          exports.Buf16 = Array;
          exports.Buf32 = Array;
          exports.assign(exports, fnUntyped);
        }
      };
      exports.setTyped(TYPED_OK);
    }
  });

  // ../../../../../opt/npm-tools/node_modules/pako/lib/zlib/trees.js
  var require_trees = __commonJS({
    "../../../../../opt/npm-tools/node_modules/pako/lib/zlib/trees.js"(exports) {
      "use strict";
      var utils = require_common();
      var Z_FIXED = 4;
      var Z_BINARY = 0;
      var Z_TEXT = 1;
      var Z_UNKNOWN = 2;
      function zero(buf) {
        var len = buf.length;
        while (--len >= 0) {
          buf[len] = 0;
        }
      }
      var STORED_BLOCK = 0;
      var STATIC_TREES = 1;
      var DYN_TREES = 2;
      var MIN_MATCH = 3;
      var MAX_MATCH = 258;
      var LENGTH_CODES = 29;
      var LITERALS = 256;
      var L_CODES = LITERALS + 1 + LENGTH_CODES;
      var D_CODES = 30;
      var BL_CODES = 19;
      var HEAP_SIZE = 2 * L_CODES + 1;
      var MAX_BITS = 15;
      var Buf_size = 16;
      var MAX_BL_BITS = 7;
      var END_BLOCK = 256;
      var REP_3_6 = 16;
      var REPZ_3_10 = 17;
      var REPZ_11_138 = 18;
      var extra_lbits = (
        /* extra bits for each length code */
        [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0]
      );
      var extra_dbits = (
        /* extra bits for each distance code */
        [0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13]
      );
      var extra_blbits = (
        /* extra bits for each bit length code */
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 3, 7]
      );
      var bl_order = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15];
      var DIST_CODE_LEN = 512;
      var static_ltree = new Array((L_CODES + 2) * 2);
      zero(static_ltree);
      var static_dtree = new Array(D_CODES * 2);
      zero(static_dtree);
      var _dist_code = new Array(DIST_CODE_LEN);
      zero(_dist_code);
      var _length_code = new Array(MAX_MATCH - MIN_MATCH + 1);
      zero(_length_code);
      var base_length = new Array(LENGTH_CODES);
      zero(base_length);
      var base_dist = new Array(D_CODES);
      zero(base_dist);
      function StaticTreeDesc(static_tree, extra_bits, extra_base, elems, max_length) {
        this.static_tree = static_tree;
        this.extra_bits = extra_bits;
        this.extra_base = extra_base;
        this.elems = elems;
        this.max_length = max_length;
        this.has_stree = static_tree && static_tree.length;
      }
      var static_l_desc;
      var static_d_desc;
      var static_bl_desc;
      function TreeDesc(dyn_tree, stat_desc) {
        this.dyn_tree = dyn_tree;
        this.max_code = 0;
        this.stat_desc = stat_desc;
      }
      function d_code(dist) {
        return dist < 256 ? _dist_code[dist] : _dist_code[256 + (dist >>> 7)];
      }
      function put_short(s, w) {
        s.pending_buf[s.pending++] = w & 255;
        s.pending_buf[s.pending++] = w >>> 8 & 255;
      }
      function send_bits(s, value, length) {
        if (s.bi_valid > Buf_size - length) {
          s.bi_buf |= value << s.bi_valid & 65535;
          put_short(s, s.bi_buf);
          s.bi_buf = value >> Buf_size - s.bi_valid;
          s.bi_valid += length - Buf_size;
        } else {
          s.bi_buf |= value << s.bi_valid & 65535;
          s.bi_valid += length;
        }
      }
      function send_code(s, c, tree) {
        send_bits(
          s,
          tree[c * 2],
          tree[c * 2 + 1]
          /*.Len*/
        );
      }
      function bi_reverse(code, len) {
        var res = 0;
        do {
          res |= code & 1;
          code >>>= 1;
          res <<= 1;
        } while (--len > 0);
        return res >>> 1;
      }
      function bi_flush(s) {
        if (s.bi_valid === 16) {
          put_short(s, s.bi_buf);
          s.bi_buf = 0;
          s.bi_valid = 0;
        } else if (s.bi_valid >= 8) {
          s.pending_buf[s.pending++] = s.bi_buf & 255;
          s.bi_buf >>= 8;
          s.bi_valid -= 8;
        }
      }
      function gen_bitlen(s, desc) {
        var tree = desc.dyn_tree;
        var max_code = desc.max_code;
        var stree = desc.stat_desc.static_tree;
        var has_stree = desc.stat_desc.has_stree;
        var extra = desc.stat_desc.extra_bits;
        var base = desc.stat_desc.extra_base;
        var max_length = desc.stat_desc.max_length;
        var h2;
        var n, m;
        var bits;
        var xbits;
        var f;
        var overflow = 0;
        for (bits = 0; bits <= MAX_BITS; bits++) {
          s.bl_count[bits] = 0;
        }
        tree[s.heap[s.heap_max] * 2 + 1] = 0;
        for (h2 = s.heap_max + 1; h2 < HEAP_SIZE; h2++) {
          n = s.heap[h2];
          bits = tree[tree[n * 2 + 1] * 2 + 1] + 1;
          if (bits > max_length) {
            bits = max_length;
            overflow++;
          }
          tree[n * 2 + 1] = bits;
          if (n > max_code) {
            continue;
          }
          s.bl_count[bits]++;
          xbits = 0;
          if (n >= base) {
            xbits = extra[n - base];
          }
          f = tree[n * 2];
          s.opt_len += f * (bits + xbits);
          if (has_stree) {
            s.static_len += f * (stree[n * 2 + 1] + xbits);
          }
        }
        if (overflow === 0) {
          return;
        }
        do {
          bits = max_length - 1;
          while (s.bl_count[bits] === 0) {
            bits--;
          }
          s.bl_count[bits]--;
          s.bl_count[bits + 1] += 2;
          s.bl_count[max_length]--;
          overflow -= 2;
        } while (overflow > 0);
        for (bits = max_length; bits !== 0; bits--) {
          n = s.bl_count[bits];
          while (n !== 0) {
            m = s.heap[--h2];
            if (m > max_code) {
              continue;
            }
            if (tree[m * 2 + 1] !== bits) {
              s.opt_len += (bits - tree[m * 2 + 1]) * tree[m * 2];
              tree[m * 2 + 1] = bits;
            }
            n--;
          }
        }
      }
      function gen_codes(tree, max_code, bl_count) {
        var next_code = new Array(MAX_BITS + 1);
        var code = 0;
        var bits;
        var n;
        for (bits = 1; bits <= MAX_BITS; bits++) {
          next_code[bits] = code = code + bl_count[bits - 1] << 1;
        }
        for (n = 0; n <= max_code; n++) {
          var len = tree[n * 2 + 1];
          if (len === 0) {
            continue;
          }
          tree[n * 2] = bi_reverse(next_code[len]++, len);
        }
      }
      function tr_static_init() {
        var n;
        var bits;
        var length;
        var code;
        var dist;
        var bl_count = new Array(MAX_BITS + 1);
        length = 0;
        for (code = 0; code < LENGTH_CODES - 1; code++) {
          base_length[code] = length;
          for (n = 0; n < 1 << extra_lbits[code]; n++) {
            _length_code[length++] = code;
          }
        }
        _length_code[length - 1] = code;
        dist = 0;
        for (code = 0; code < 16; code++) {
          base_dist[code] = dist;
          for (n = 0; n < 1 << extra_dbits[code]; n++) {
            _dist_code[dist++] = code;
          }
        }
        dist >>= 7;
        for (; code < D_CODES; code++) {
          base_dist[code] = dist << 7;
          for (n = 0; n < 1 << extra_dbits[code] - 7; n++) {
            _dist_code[256 + dist++] = code;
          }
        }
        for (bits = 0; bits <= MAX_BITS; bits++) {
          bl_count[bits] = 0;
        }
        n = 0;
        while (n <= 143) {
          static_ltree[n * 2 + 1] = 8;
          n++;
          bl_count[8]++;
        }
        while (n <= 255) {
          static_ltree[n * 2 + 1] = 9;
          n++;
          bl_count[9]++;
        }
        while (n <= 279) {
          static_ltree[n * 2 + 1] = 7;
          n++;
          bl_count[7]++;
        }
        while (n <= 287) {
          static_ltree[n * 2 + 1] = 8;
          n++;
          bl_count[8]++;
        }
        gen_codes(static_ltree, L_CODES + 1, bl_count);
        for (n = 0; n < D_CODES; n++) {
          static_dtree[n * 2 + 1] = 5;
          static_dtree[n * 2] = bi_reverse(n, 5);
        }
        static_l_desc = new StaticTreeDesc(static_ltree, extra_lbits, LITERALS + 1, L_CODES, MAX_BITS);
        static_d_desc = new StaticTreeDesc(static_dtree, extra_dbits, 0, D_CODES, MAX_BITS);
        static_bl_desc = new StaticTreeDesc(new Array(0), extra_blbits, 0, BL_CODES, MAX_BL_BITS);
      }
      function init_block(s) {
        var n;
        for (n = 0; n < L_CODES; n++) {
          s.dyn_ltree[n * 2] = 0;
        }
        for (n = 0; n < D_CODES; n++) {
          s.dyn_dtree[n * 2] = 0;
        }
        for (n = 0; n < BL_CODES; n++) {
          s.bl_tree[n * 2] = 0;
        }
        s.dyn_ltree[END_BLOCK * 2] = 1;
        s.opt_len = s.static_len = 0;
        s.last_lit = s.matches = 0;
      }
      function bi_windup(s) {
        if (s.bi_valid > 8) {
          put_short(s, s.bi_buf);
        } else if (s.bi_valid > 0) {
          s.pending_buf[s.pending++] = s.bi_buf;
        }
        s.bi_buf = 0;
        s.bi_valid = 0;
      }
      function copy_block(s, buf, len, header) {
        bi_windup(s);
        if (header) {
          put_short(s, len);
          put_short(s, ~len);
        }
        utils.arraySet(s.pending_buf, s.window, buf, len, s.pending);
        s.pending += len;
      }
      function smaller(tree, n, m, depth) {
        var _n2 = n * 2;
        var _m2 = m * 2;
        return tree[_n2] < tree[_m2] || tree[_n2] === tree[_m2] && depth[n] <= depth[m];
      }
      function pqdownheap(s, tree, k) {
        var v = s.heap[k];
        var j = k << 1;
        while (j <= s.heap_len) {
          if (j < s.heap_len && smaller(tree, s.heap[j + 1], s.heap[j], s.depth)) {
            j++;
          }
          if (smaller(tree, v, s.heap[j], s.depth)) {
            break;
          }
          s.heap[k] = s.heap[j];
          k = j;
          j <<= 1;
        }
        s.heap[k] = v;
      }
      function compress_block(s, ltree, dtree) {
        var dist;
        var lc;
        var lx = 0;
        var code;
        var extra;
        if (s.last_lit !== 0) {
          do {
            dist = s.pending_buf[s.d_buf + lx * 2] << 8 | s.pending_buf[s.d_buf + lx * 2 + 1];
            lc = s.pending_buf[s.l_buf + lx];
            lx++;
            if (dist === 0) {
              send_code(s, lc, ltree);
            } else {
              code = _length_code[lc];
              send_code(s, code + LITERALS + 1, ltree);
              extra = extra_lbits[code];
              if (extra !== 0) {
                lc -= base_length[code];
                send_bits(s, lc, extra);
              }
              dist--;
              code = d_code(dist);
              send_code(s, code, dtree);
              extra = extra_dbits[code];
              if (extra !== 0) {
                dist -= base_dist[code];
                send_bits(s, dist, extra);
              }
            }
          } while (lx < s.last_lit);
        }
        send_code(s, END_BLOCK, ltree);
      }
      function build_tree(s, desc) {
        var tree = desc.dyn_tree;
        var stree = desc.stat_desc.static_tree;
        var has_stree = desc.stat_desc.has_stree;
        var elems = desc.stat_desc.elems;
        var n, m;
        var max_code = -1;
        var node;
        s.heap_len = 0;
        s.heap_max = HEAP_SIZE;
        for (n = 0; n < elems; n++) {
          if (tree[n * 2] !== 0) {
            s.heap[++s.heap_len] = max_code = n;
            s.depth[n] = 0;
          } else {
            tree[n * 2 + 1] = 0;
          }
        }
        while (s.heap_len < 2) {
          node = s.heap[++s.heap_len] = max_code < 2 ? ++max_code : 0;
          tree[node * 2] = 1;
          s.depth[node] = 0;
          s.opt_len--;
          if (has_stree) {
            s.static_len -= stree[node * 2 + 1];
          }
        }
        desc.max_code = max_code;
        for (n = s.heap_len >> 1; n >= 1; n--) {
          pqdownheap(s, tree, n);
        }
        node = elems;
        do {
          n = s.heap[
            1
            /*SMALLEST*/
          ];
          s.heap[
            1
            /*SMALLEST*/
          ] = s.heap[s.heap_len--];
          pqdownheap(
            s,
            tree,
            1
            /*SMALLEST*/
          );
          m = s.heap[
            1
            /*SMALLEST*/
          ];
          s.heap[--s.heap_max] = n;
          s.heap[--s.heap_max] = m;
          tree[node * 2] = tree[n * 2] + tree[m * 2];
          s.depth[node] = (s.depth[n] >= s.depth[m] ? s.depth[n] : s.depth[m]) + 1;
          tree[n * 2 + 1] = tree[m * 2 + 1] = node;
          s.heap[
            1
            /*SMALLEST*/
          ] = node++;
          pqdownheap(
            s,
            tree,
            1
            /*SMALLEST*/
          );
        } while (s.heap_len >= 2);
        s.heap[--s.heap_max] = s.heap[
          1
          /*SMALLEST*/
        ];
        gen_bitlen(s, desc);
        gen_codes(tree, max_code, s.bl_count);
      }
      function scan_tree(s, tree, max_code) {
        var n;
        var prevlen = -1;
        var curlen;
        var nextlen = tree[0 * 2 + 1];
        var count = 0;
        var max_count = 7;
        var min_count = 4;
        if (nextlen === 0) {
          max_count = 138;
          min_count = 3;
        }
        tree[(max_code + 1) * 2 + 1] = 65535;
        for (n = 0; n <= max_code; n++) {
          curlen = nextlen;
          nextlen = tree[(n + 1) * 2 + 1];
          if (++count < max_count && curlen === nextlen) {
            continue;
          } else if (count < min_count) {
            s.bl_tree[curlen * 2] += count;
          } else if (curlen !== 0) {
            if (curlen !== prevlen) {
              s.bl_tree[curlen * 2]++;
            }
            s.bl_tree[REP_3_6 * 2]++;
          } else if (count <= 10) {
            s.bl_tree[REPZ_3_10 * 2]++;
          } else {
            s.bl_tree[REPZ_11_138 * 2]++;
          }
          count = 0;
          prevlen = curlen;
          if (nextlen === 0) {
            max_count = 138;
            min_count = 3;
          } else if (curlen === nextlen) {
            max_count = 6;
            min_count = 3;
          } else {
            max_count = 7;
            min_count = 4;
          }
        }
      }
      function send_tree(s, tree, max_code) {
        var n;
        var prevlen = -1;
        var curlen;
        var nextlen = tree[0 * 2 + 1];
        var count = 0;
        var max_count = 7;
        var min_count = 4;
        if (nextlen === 0) {
          max_count = 138;
          min_count = 3;
        }
        for (n = 0; n <= max_code; n++) {
          curlen = nextlen;
          nextlen = tree[(n + 1) * 2 + 1];
          if (++count < max_count && curlen === nextlen) {
            continue;
          } else if (count < min_count) {
            do {
              send_code(s, curlen, s.bl_tree);
            } while (--count !== 0);
          } else if (curlen !== 0) {
            if (curlen !== prevlen) {
              send_code(s, curlen, s.bl_tree);
              count--;
            }
            send_code(s, REP_3_6, s.bl_tree);
            send_bits(s, count - 3, 2);
          } else if (count <= 10) {
            send_code(s, REPZ_3_10, s.bl_tree);
            send_bits(s, count - 3, 3);
          } else {
            send_code(s, REPZ_11_138, s.bl_tree);
            send_bits(s, count - 11, 7);
          }
          count = 0;
          prevlen = curlen;
          if (nextlen === 0) {
            max_count = 138;
            min_count = 3;
          } else if (curlen === nextlen) {
            max_count = 6;
            min_count = 3;
          } else {
            max_count = 7;
            min_count = 4;
          }
        }
      }
      function build_bl_tree(s) {
        var max_blindex;
        scan_tree(s, s.dyn_ltree, s.l_desc.max_code);
        scan_tree(s, s.dyn_dtree, s.d_desc.max_code);
        build_tree(s, s.bl_desc);
        for (max_blindex = BL_CODES - 1; max_blindex >= 3; max_blindex--) {
          if (s.bl_tree[bl_order[max_blindex] * 2 + 1] !== 0) {
            break;
          }
        }
        s.opt_len += 3 * (max_blindex + 1) + 5 + 5 + 4;
        return max_blindex;
      }
      function send_all_trees(s, lcodes, dcodes, blcodes) {
        var rank;
        send_bits(s, lcodes - 257, 5);
        send_bits(s, dcodes - 1, 5);
        send_bits(s, blcodes - 4, 4);
        for (rank = 0; rank < blcodes; rank++) {
          send_bits(s, s.bl_tree[bl_order[rank] * 2 + 1], 3);
        }
        send_tree(s, s.dyn_ltree, lcodes - 1);
        send_tree(s, s.dyn_dtree, dcodes - 1);
      }
      function detect_data_type(s) {
        var black_mask = 4093624447;
        var n;
        for (n = 0; n <= 31; n++, black_mask >>>= 1) {
          if (black_mask & 1 && s.dyn_ltree[n * 2] !== 0) {
            return Z_BINARY;
          }
        }
        if (s.dyn_ltree[9 * 2] !== 0 || s.dyn_ltree[10 * 2] !== 0 || s.dyn_ltree[13 * 2] !== 0) {
          return Z_TEXT;
        }
        for (n = 32; n < LITERALS; n++) {
          if (s.dyn_ltree[n * 2] !== 0) {
            return Z_TEXT;
          }
        }
        return Z_BINARY;
      }
      var static_init_done = false;
      function _tr_init(s) {
        if (!static_init_done) {
          tr_static_init();
          static_init_done = true;
        }
        s.l_desc = new TreeDesc(s.dyn_ltree, static_l_desc);
        s.d_desc = new TreeDesc(s.dyn_dtree, static_d_desc);
        s.bl_desc = new TreeDesc(s.bl_tree, static_bl_desc);
        s.bi_buf = 0;
        s.bi_valid = 0;
        init_block(s);
      }
      function _tr_stored_block(s, buf, stored_len, last) {
        send_bits(s, (STORED_BLOCK << 1) + (last ? 1 : 0), 3);
        copy_block(s, buf, stored_len, true);
      }
      function _tr_align(s) {
        send_bits(s, STATIC_TREES << 1, 3);
        send_code(s, END_BLOCK, static_ltree);
        bi_flush(s);
      }
      function _tr_flush_block(s, buf, stored_len, last) {
        var opt_lenb, static_lenb;
        var max_blindex = 0;
        if (s.level > 0) {
          if (s.strm.data_type === Z_UNKNOWN) {
            s.strm.data_type = detect_data_type(s);
          }
          build_tree(s, s.l_desc);
          build_tree(s, s.d_desc);
          max_blindex = build_bl_tree(s);
          opt_lenb = s.opt_len + 3 + 7 >>> 3;
          static_lenb = s.static_len + 3 + 7 >>> 3;
          if (static_lenb <= opt_lenb) {
            opt_lenb = static_lenb;
          }
        } else {
          opt_lenb = static_lenb = stored_len + 5;
        }
        if (stored_len + 4 <= opt_lenb && buf !== -1) {
          _tr_stored_block(s, buf, stored_len, last);
        } else if (s.strategy === Z_FIXED || static_lenb === opt_lenb) {
          send_bits(s, (STATIC_TREES << 1) + (last ? 1 : 0), 3);
          compress_block(s, static_ltree, static_dtree);
        } else {
          send_bits(s, (DYN_TREES << 1) + (last ? 1 : 0), 3);
          send_all_trees(s, s.l_desc.max_code + 1, s.d_desc.max_code + 1, max_blindex + 1);
          compress_block(s, s.dyn_ltree, s.dyn_dtree);
        }
        init_block(s);
        if (last) {
          bi_windup(s);
        }
      }
      function _tr_tally(s, dist, lc) {
        s.pending_buf[s.d_buf + s.last_lit * 2] = dist >>> 8 & 255;
        s.pending_buf[s.d_buf + s.last_lit * 2 + 1] = dist & 255;
        s.pending_buf[s.l_buf + s.last_lit] = lc & 255;
        s.last_lit++;
        if (dist === 0) {
          s.dyn_ltree[lc * 2]++;
        } else {
          s.matches++;
          dist--;
          s.dyn_ltree[(_length_code[lc] + LITERALS + 1) * 2]++;
          s.dyn_dtree[d_code(dist) * 2]++;
        }
        return s.last_lit === s.lit_bufsize - 1;
      }
      exports._tr_init = _tr_init;
      exports._tr_stored_block = _tr_stored_block;
      exports._tr_flush_block = _tr_flush_block;
      exports._tr_tally = _tr_tally;
      exports._tr_align = _tr_align;
    }
  });

  // ../../../../../opt/npm-tools/node_modules/pako/lib/zlib/adler32.js
  var require_adler32 = __commonJS({
    "../../../../../opt/npm-tools/node_modules/pako/lib/zlib/adler32.js"(exports, module) {
      "use strict";
      function adler32(adler, buf, len, pos) {
        var s1 = adler & 65535 | 0, s2 = adler >>> 16 & 65535 | 0, n = 0;
        while (len !== 0) {
          n = len > 2e3 ? 2e3 : len;
          len -= n;
          do {
            s1 = s1 + buf[pos++] | 0;
            s2 = s2 + s1 | 0;
          } while (--n);
          s1 %= 65521;
          s2 %= 65521;
        }
        return s1 | s2 << 16 | 0;
      }
      module.exports = adler32;
    }
  });

  // ../../../../../opt/npm-tools/node_modules/pako/lib/zlib/crc32.js
  var require_crc32 = __commonJS({
    "../../../../../opt/npm-tools/node_modules/pako/lib/zlib/crc32.js"(exports, module) {
      "use strict";
      function makeTable() {
        var c, table = [];
        for (var n = 0; n < 256; n++) {
          c = n;
          for (var k = 0; k < 8; k++) {
            c = c & 1 ? 3988292384 ^ c >>> 1 : c >>> 1;
          }
          table[n] = c;
        }
        return table;
      }
      var crcTable = makeTable();
      function crc323(crc, buf, len, pos) {
        var t = crcTable, end = pos + len;
        crc ^= -1;
        for (var i = pos; i < end; i++) {
          crc = crc >>> 8 ^ t[(crc ^ buf[i]) & 255];
        }
        return crc ^ -1;
      }
      module.exports = crc323;
    }
  });

  // ../../../../../opt/npm-tools/node_modules/pako/lib/zlib/messages.js
  var require_messages = __commonJS({
    "../../../../../opt/npm-tools/node_modules/pako/lib/zlib/messages.js"(exports, module) {
      "use strict";
      module.exports = {
        2: "need dictionary",
        /* Z_NEED_DICT       2  */
        1: "stream end",
        /* Z_STREAM_END      1  */
        0: "",
        /* Z_OK              0  */
        "-1": "file error",
        /* Z_ERRNO         (-1) */
        "-2": "stream error",
        /* Z_STREAM_ERROR  (-2) */
        "-3": "data error",
        /* Z_DATA_ERROR    (-3) */
        "-4": "insufficient memory",
        /* Z_MEM_ERROR     (-4) */
        "-5": "buffer error",
        /* Z_BUF_ERROR     (-5) */
        "-6": "incompatible version"
        /* Z_VERSION_ERROR (-6) */
      };
    }
  });

  // ../../../../../opt/npm-tools/node_modules/pako/lib/zlib/deflate.js
  var require_deflate = __commonJS({
    "../../../../../opt/npm-tools/node_modules/pako/lib/zlib/deflate.js"(exports) {
      "use strict";
      var utils = require_common();
      var trees = require_trees();
      var adler32 = require_adler32();
      var crc323 = require_crc32();
      var msg = require_messages();
      var Z_NO_FLUSH = 0;
      var Z_PARTIAL_FLUSH = 1;
      var Z_FULL_FLUSH = 3;
      var Z_FINISH = 4;
      var Z_BLOCK = 5;
      var Z_OK = 0;
      var Z_STREAM_END = 1;
      var Z_STREAM_ERROR = -2;
      var Z_DATA_ERROR = -3;
      var Z_BUF_ERROR = -5;
      var Z_DEFAULT_COMPRESSION = -1;
      var Z_FILTERED = 1;
      var Z_HUFFMAN_ONLY = 2;
      var Z_RLE = 3;
      var Z_FIXED = 4;
      var Z_DEFAULT_STRATEGY = 0;
      var Z_UNKNOWN = 2;
      var Z_DEFLATED = 8;
      var MAX_MEM_LEVEL = 9;
      var MAX_WBITS = 15;
      var DEF_MEM_LEVEL = 8;
      var LENGTH_CODES = 29;
      var LITERALS = 256;
      var L_CODES = LITERALS + 1 + LENGTH_CODES;
      var D_CODES = 30;
      var BL_CODES = 19;
      var HEAP_SIZE = 2 * L_CODES + 1;
      var MAX_BITS = 15;
      var MIN_MATCH = 3;
      var MAX_MATCH = 258;
      var MIN_LOOKAHEAD = MAX_MATCH + MIN_MATCH + 1;
      var PRESET_DICT = 32;
      var INIT_STATE = 42;
      var EXTRA_STATE = 69;
      var NAME_STATE = 73;
      var COMMENT_STATE = 91;
      var HCRC_STATE = 103;
      var BUSY_STATE = 113;
      var FINISH_STATE = 666;
      var BS_NEED_MORE = 1;
      var BS_BLOCK_DONE = 2;
      var BS_FINISH_STARTED = 3;
      var BS_FINISH_DONE = 4;
      var OS_CODE = 3;
      function err(strm, errorCode) {
        strm.msg = msg[errorCode];
        return errorCode;
      }
      function rank(f) {
        return (f << 1) - (f > 4 ? 9 : 0);
      }
      function zero(buf) {
        var len = buf.length;
        while (--len >= 0) {
          buf[len] = 0;
        }
      }
      function flush_pending(strm) {
        var s = strm.state;
        var len = s.pending;
        if (len > strm.avail_out) {
          len = strm.avail_out;
        }
        if (len === 0) {
          return;
        }
        utils.arraySet(strm.output, s.pending_buf, s.pending_out, len, strm.next_out);
        strm.next_out += len;
        s.pending_out += len;
        strm.total_out += len;
        strm.avail_out -= len;
        s.pending -= len;
        if (s.pending === 0) {
          s.pending_out = 0;
        }
      }
      function flush_block_only(s, last) {
        trees._tr_flush_block(s, s.block_start >= 0 ? s.block_start : -1, s.strstart - s.block_start, last);
        s.block_start = s.strstart;
        flush_pending(s.strm);
      }
      function put_byte(s, b) {
        s.pending_buf[s.pending++] = b;
      }
      function putShortMSB(s, b) {
        s.pending_buf[s.pending++] = b >>> 8 & 255;
        s.pending_buf[s.pending++] = b & 255;
      }
      function read_buf(strm, buf, start, size) {
        var len = strm.avail_in;
        if (len > size) {
          len = size;
        }
        if (len === 0) {
          return 0;
        }
        strm.avail_in -= len;
        utils.arraySet(buf, strm.input, strm.next_in, len, start);
        if (strm.state.wrap === 1) {
          strm.adler = adler32(strm.adler, buf, len, start);
        } else if (strm.state.wrap === 2) {
          strm.adler = crc323(strm.adler, buf, len, start);
        }
        strm.next_in += len;
        strm.total_in += len;
        return len;
      }
      function longest_match(s, cur_match) {
        var chain_length = s.max_chain_length;
        var scan = s.strstart;
        var match;
        var len;
        var best_len = s.prev_length;
        var nice_match = s.nice_match;
        var limit = s.strstart > s.w_size - MIN_LOOKAHEAD ? s.strstart - (s.w_size - MIN_LOOKAHEAD) : 0;
        var _win = s.window;
        var wmask = s.w_mask;
        var prev = s.prev;
        var strend = s.strstart + MAX_MATCH;
        var scan_end1 = _win[scan + best_len - 1];
        var scan_end = _win[scan + best_len];
        if (s.prev_length >= s.good_match) {
          chain_length >>= 2;
        }
        if (nice_match > s.lookahead) {
          nice_match = s.lookahead;
        }
        do {
          match = cur_match;
          if (_win[match + best_len] !== scan_end || _win[match + best_len - 1] !== scan_end1 || _win[match] !== _win[scan] || _win[++match] !== _win[scan + 1]) {
            continue;
          }
          scan += 2;
          match++;
          do {
          } while (_win[++scan] === _win[++match] && _win[++scan] === _win[++match] && _win[++scan] === _win[++match] && _win[++scan] === _win[++match] && _win[++scan] === _win[++match] && _win[++scan] === _win[++match] && _win[++scan] === _win[++match] && _win[++scan] === _win[++match] && scan < strend);
          len = MAX_MATCH - (strend - scan);
          scan = strend - MAX_MATCH;
          if (len > best_len) {
            s.match_start = cur_match;
            best_len = len;
            if (len >= nice_match) {
              break;
            }
            scan_end1 = _win[scan + best_len - 1];
            scan_end = _win[scan + best_len];
          }
        } while ((cur_match = prev[cur_match & wmask]) > limit && --chain_length !== 0);
        if (best_len <= s.lookahead) {
          return best_len;
        }
        return s.lookahead;
      }
      function fill_window(s) {
        var _w_size = s.w_size;
        var p, n, m, more, str;
        do {
          more = s.window_size - s.lookahead - s.strstart;
          if (s.strstart >= _w_size + (_w_size - MIN_LOOKAHEAD)) {
            utils.arraySet(s.window, s.window, _w_size, _w_size, 0);
            s.match_start -= _w_size;
            s.strstart -= _w_size;
            s.block_start -= _w_size;
            n = s.hash_size;
            p = n;
            do {
              m = s.head[--p];
              s.head[p] = m >= _w_size ? m - _w_size : 0;
            } while (--n);
            n = _w_size;
            p = n;
            do {
              m = s.prev[--p];
              s.prev[p] = m >= _w_size ? m - _w_size : 0;
            } while (--n);
            more += _w_size;
          }
          if (s.strm.avail_in === 0) {
            break;
          }
          n = read_buf(s.strm, s.window, s.strstart + s.lookahead, more);
          s.lookahead += n;
          if (s.lookahead + s.insert >= MIN_MATCH) {
            str = s.strstart - s.insert;
            s.ins_h = s.window[str];
            s.ins_h = (s.ins_h << s.hash_shift ^ s.window[str + 1]) & s.hash_mask;
            while (s.insert) {
              s.ins_h = (s.ins_h << s.hash_shift ^ s.window[str + MIN_MATCH - 1]) & s.hash_mask;
              s.prev[str & s.w_mask] = s.head[s.ins_h];
              s.head[s.ins_h] = str;
              str++;
              s.insert--;
              if (s.lookahead + s.insert < MIN_MATCH) {
                break;
              }
            }
          }
        } while (s.lookahead < MIN_LOOKAHEAD && s.strm.avail_in !== 0);
      }
      function deflate_stored(s, flush) {
        var max_block_size = 65535;
        if (max_block_size > s.pending_buf_size - 5) {
          max_block_size = s.pending_buf_size - 5;
        }
        for (; ; ) {
          if (s.lookahead <= 1) {
            fill_window(s);
            if (s.lookahead === 0 && flush === Z_NO_FLUSH) {
              return BS_NEED_MORE;
            }
            if (s.lookahead === 0) {
              break;
            }
          }
          s.strstart += s.lookahead;
          s.lookahead = 0;
          var max_start = s.block_start + max_block_size;
          if (s.strstart === 0 || s.strstart >= max_start) {
            s.lookahead = s.strstart - max_start;
            s.strstart = max_start;
            flush_block_only(s, false);
            if (s.strm.avail_out === 0) {
              return BS_NEED_MORE;
            }
          }
          if (s.strstart - s.block_start >= s.w_size - MIN_LOOKAHEAD) {
            flush_block_only(s, false);
            if (s.strm.avail_out === 0) {
              return BS_NEED_MORE;
            }
          }
        }
        s.insert = 0;
        if (flush === Z_FINISH) {
          flush_block_only(s, true);
          if (s.strm.avail_out === 0) {
            return BS_FINISH_STARTED;
          }
          return BS_FINISH_DONE;
        }
        if (s.strstart > s.block_start) {
          flush_block_only(s, false);
          if (s.strm.avail_out === 0) {
            return BS_NEED_MORE;
          }
        }
        return BS_NEED_MORE;
      }
      function deflate_fast(s, flush) {
        var hash_head;
        var bflush;
        for (; ; ) {
          if (s.lookahead < MIN_LOOKAHEAD) {
            fill_window(s);
            if (s.lookahead < MIN_LOOKAHEAD && flush === Z_NO_FLUSH) {
              return BS_NEED_MORE;
            }
            if (s.lookahead === 0) {
              break;
            }
          }
          hash_head = 0;
          if (s.lookahead >= MIN_MATCH) {
            s.ins_h = (s.ins_h << s.hash_shift ^ s.window[s.strstart + MIN_MATCH - 1]) & s.hash_mask;
            hash_head = s.prev[s.strstart & s.w_mask] = s.head[s.ins_h];
            s.head[s.ins_h] = s.strstart;
          }
          if (hash_head !== 0 && s.strstart - hash_head <= s.w_size - MIN_LOOKAHEAD) {
            s.match_length = longest_match(s, hash_head);
          }
          if (s.match_length >= MIN_MATCH) {
            bflush = trees._tr_tally(s, s.strstart - s.match_start, s.match_length - MIN_MATCH);
            s.lookahead -= s.match_length;
            if (s.match_length <= s.max_lazy_match && s.lookahead >= MIN_MATCH) {
              s.match_length--;
              do {
                s.strstart++;
                s.ins_h = (s.ins_h << s.hash_shift ^ s.window[s.strstart + MIN_MATCH - 1]) & s.hash_mask;
                hash_head = s.prev[s.strstart & s.w_mask] = s.head[s.ins_h];
                s.head[s.ins_h] = s.strstart;
              } while (--s.match_length !== 0);
              s.strstart++;
            } else {
              s.strstart += s.match_length;
              s.match_length = 0;
              s.ins_h = s.window[s.strstart];
              s.ins_h = (s.ins_h << s.hash_shift ^ s.window[s.strstart + 1]) & s.hash_mask;
            }
          } else {
            bflush = trees._tr_tally(s, 0, s.window[s.strstart]);
            s.lookahead--;
            s.strstart++;
          }
          if (bflush) {
            flush_block_only(s, false);
            if (s.strm.avail_out === 0) {
              return BS_NEED_MORE;
            }
          }
        }
        s.insert = s.strstart < MIN_MATCH - 1 ? s.strstart : MIN_MATCH - 1;
        if (flush === Z_FINISH) {
          flush_block_only(s, true);
          if (s.strm.avail_out === 0) {
            return BS_FINISH_STARTED;
          }
          return BS_FINISH_DONE;
        }
        if (s.last_lit) {
          flush_block_only(s, false);
          if (s.strm.avail_out === 0) {
            return BS_NEED_MORE;
          }
        }
        return BS_BLOCK_DONE;
      }
      function deflate_slow(s, flush) {
        var hash_head;
        var bflush;
        var max_insert;
        for (; ; ) {
          if (s.lookahead < MIN_LOOKAHEAD) {
            fill_window(s);
            if (s.lookahead < MIN_LOOKAHEAD && flush === Z_NO_FLUSH) {
              return BS_NEED_MORE;
            }
            if (s.lookahead === 0) {
              break;
            }
          }
          hash_head = 0;
          if (s.lookahead >= MIN_MATCH) {
            s.ins_h = (s.ins_h << s.hash_shift ^ s.window[s.strstart + MIN_MATCH - 1]) & s.hash_mask;
            hash_head = s.prev[s.strstart & s.w_mask] = s.head[s.ins_h];
            s.head[s.ins_h] = s.strstart;
          }
          s.prev_length = s.match_length;
          s.prev_match = s.match_start;
          s.match_length = MIN_MATCH - 1;
          if (hash_head !== 0 && s.prev_length < s.max_lazy_match && s.strstart - hash_head <= s.w_size - MIN_LOOKAHEAD) {
            s.match_length = longest_match(s, hash_head);
            if (s.match_length <= 5 && (s.strategy === Z_FILTERED || s.match_length === MIN_MATCH && s.strstart - s.match_start > 4096)) {
              s.match_length = MIN_MATCH - 1;
            }
          }
          if (s.prev_length >= MIN_MATCH && s.match_length <= s.prev_length) {
            max_insert = s.strstart + s.lookahead - MIN_MATCH;
            bflush = trees._tr_tally(s, s.strstart - 1 - s.prev_match, s.prev_length - MIN_MATCH);
            s.lookahead -= s.prev_length - 1;
            s.prev_length -= 2;
            do {
              if (++s.strstart <= max_insert) {
                s.ins_h = (s.ins_h << s.hash_shift ^ s.window[s.strstart + MIN_MATCH - 1]) & s.hash_mask;
                hash_head = s.prev[s.strstart & s.w_mask] = s.head[s.ins_h];
                s.head[s.ins_h] = s.strstart;
              }
            } while (--s.prev_length !== 0);
            s.match_available = 0;
            s.match_length = MIN_MATCH - 1;
            s.strstart++;
            if (bflush) {
              flush_block_only(s, false);
              if (s.strm.avail_out === 0) {
                return BS_NEED_MORE;
              }
            }
          } else if (s.match_available) {
            bflush = trees._tr_tally(s, 0, s.window[s.strstart - 1]);
            if (bflush) {
              flush_block_only(s, false);
            }
            s.strstart++;
            s.lookahead--;
            if (s.strm.avail_out === 0) {
              return BS_NEED_MORE;
            }
          } else {
            s.match_available = 1;
            s.strstart++;
            s.lookahead--;
          }
        }
        if (s.match_available) {
          bflush = trees._tr_tally(s, 0, s.window[s.strstart - 1]);
          s.match_available = 0;
        }
        s.insert = s.strstart < MIN_MATCH - 1 ? s.strstart : MIN_MATCH - 1;
        if (flush === Z_FINISH) {
          flush_block_only(s, true);
          if (s.strm.avail_out === 0) {
            return BS_FINISH_STARTED;
          }
          return BS_FINISH_DONE;
        }
        if (s.last_lit) {
          flush_block_only(s, false);
          if (s.strm.avail_out === 0) {
            return BS_NEED_MORE;
          }
        }
        return BS_BLOCK_DONE;
      }
      function deflate_rle(s, flush) {
        var bflush;
        var prev;
        var scan, strend;
        var _win = s.window;
        for (; ; ) {
          if (s.lookahead <= MAX_MATCH) {
            fill_window(s);
            if (s.lookahead <= MAX_MATCH && flush === Z_NO_FLUSH) {
              return BS_NEED_MORE;
            }
            if (s.lookahead === 0) {
              break;
            }
          }
          s.match_length = 0;
          if (s.lookahead >= MIN_MATCH && s.strstart > 0) {
            scan = s.strstart - 1;
            prev = _win[scan];
            if (prev === _win[++scan] && prev === _win[++scan] && prev === _win[++scan]) {
              strend = s.strstart + MAX_MATCH;
              do {
              } while (prev === _win[++scan] && prev === _win[++scan] && prev === _win[++scan] && prev === _win[++scan] && prev === _win[++scan] && prev === _win[++scan] && prev === _win[++scan] && prev === _win[++scan] && scan < strend);
              s.match_length = MAX_MATCH - (strend - scan);
              if (s.match_length > s.lookahead) {
                s.match_length = s.lookahead;
              }
            }
          }
          if (s.match_length >= MIN_MATCH) {
            bflush = trees._tr_tally(s, 1, s.match_length - MIN_MATCH);
            s.lookahead -= s.match_length;
            s.strstart += s.match_length;
            s.match_length = 0;
          } else {
            bflush = trees._tr_tally(s, 0, s.window[s.strstart]);
            s.lookahead--;
            s.strstart++;
          }
          if (bflush) {
            flush_block_only(s, false);
            if (s.strm.avail_out === 0) {
              return BS_NEED_MORE;
            }
          }
        }
        s.insert = 0;
        if (flush === Z_FINISH) {
          flush_block_only(s, true);
          if (s.strm.avail_out === 0) {
            return BS_FINISH_STARTED;
          }
          return BS_FINISH_DONE;
        }
        if (s.last_lit) {
          flush_block_only(s, false);
          if (s.strm.avail_out === 0) {
            return BS_NEED_MORE;
          }
        }
        return BS_BLOCK_DONE;
      }
      function deflate_huff(s, flush) {
        var bflush;
        for (; ; ) {
          if (s.lookahead === 0) {
            fill_window(s);
            if (s.lookahead === 0) {
              if (flush === Z_NO_FLUSH) {
                return BS_NEED_MORE;
              }
              break;
            }
          }
          s.match_length = 0;
          bflush = trees._tr_tally(s, 0, s.window[s.strstart]);
          s.lookahead--;
          s.strstart++;
          if (bflush) {
            flush_block_only(s, false);
            if (s.strm.avail_out === 0) {
              return BS_NEED_MORE;
            }
          }
        }
        s.insert = 0;
        if (flush === Z_FINISH) {
          flush_block_only(s, true);
          if (s.strm.avail_out === 0) {
            return BS_FINISH_STARTED;
          }
          return BS_FINISH_DONE;
        }
        if (s.last_lit) {
          flush_block_only(s, false);
          if (s.strm.avail_out === 0) {
            return BS_NEED_MORE;
          }
        }
        return BS_BLOCK_DONE;
      }
      function Config(good_length, max_lazy, nice_length, max_chain, func) {
        this.good_length = good_length;
        this.max_lazy = max_lazy;
        this.nice_length = nice_length;
        this.max_chain = max_chain;
        this.func = func;
      }
      var configuration_table;
      configuration_table = [
        /*      good lazy nice chain */
        new Config(0, 0, 0, 0, deflate_stored),
        /* 0 store only */
        new Config(4, 4, 8, 4, deflate_fast),
        /* 1 max speed, no lazy matches */
        new Config(4, 5, 16, 8, deflate_fast),
        /* 2 */
        new Config(4, 6, 32, 32, deflate_fast),
        /* 3 */
        new Config(4, 4, 16, 16, deflate_slow),
        /* 4 lazy matches */
        new Config(8, 16, 32, 32, deflate_slow),
        /* 5 */
        new Config(8, 16, 128, 128, deflate_slow),
        /* 6 */
        new Config(8, 32, 128, 256, deflate_slow),
        /* 7 */
        new Config(32, 128, 258, 1024, deflate_slow),
        /* 8 */
        new Config(32, 258, 258, 4096, deflate_slow)
        /* 9 max compression */
      ];
      function lm_init(s) {
        s.window_size = 2 * s.w_size;
        zero(s.head);
        s.max_lazy_match = configuration_table[s.level].max_lazy;
        s.good_match = configuration_table[s.level].good_length;
        s.nice_match = configuration_table[s.level].nice_length;
        s.max_chain_length = configuration_table[s.level].max_chain;
        s.strstart = 0;
        s.block_start = 0;
        s.lookahead = 0;
        s.insert = 0;
        s.match_length = s.prev_length = MIN_MATCH - 1;
        s.match_available = 0;
        s.ins_h = 0;
      }
      function DeflateState() {
        this.strm = null;
        this.status = 0;
        this.pending_buf = null;
        this.pending_buf_size = 0;
        this.pending_out = 0;
        this.pending = 0;
        this.wrap = 0;
        this.gzhead = null;
        this.gzindex = 0;
        this.method = Z_DEFLATED;
        this.last_flush = -1;
        this.w_size = 0;
        this.w_bits = 0;
        this.w_mask = 0;
        this.window = null;
        this.window_size = 0;
        this.prev = null;
        this.head = null;
        this.ins_h = 0;
        this.hash_size = 0;
        this.hash_bits = 0;
        this.hash_mask = 0;
        this.hash_shift = 0;
        this.block_start = 0;
        this.match_length = 0;
        this.prev_match = 0;
        this.match_available = 0;
        this.strstart = 0;
        this.match_start = 0;
        this.lookahead = 0;
        this.prev_length = 0;
        this.max_chain_length = 0;
        this.max_lazy_match = 0;
        this.level = 0;
        this.strategy = 0;
        this.good_match = 0;
        this.nice_match = 0;
        this.dyn_ltree = new utils.Buf16(HEAP_SIZE * 2);
        this.dyn_dtree = new utils.Buf16((2 * D_CODES + 1) * 2);
        this.bl_tree = new utils.Buf16((2 * BL_CODES + 1) * 2);
        zero(this.dyn_ltree);
        zero(this.dyn_dtree);
        zero(this.bl_tree);
        this.l_desc = null;
        this.d_desc = null;
        this.bl_desc = null;
        this.bl_count = new utils.Buf16(MAX_BITS + 1);
        this.heap = new utils.Buf16(2 * L_CODES + 1);
        zero(this.heap);
        this.heap_len = 0;
        this.heap_max = 0;
        this.depth = new utils.Buf16(2 * L_CODES + 1);
        zero(this.depth);
        this.l_buf = 0;
        this.lit_bufsize = 0;
        this.last_lit = 0;
        this.d_buf = 0;
        this.opt_len = 0;
        this.static_len = 0;
        this.matches = 0;
        this.insert = 0;
        this.bi_buf = 0;
        this.bi_valid = 0;
      }
      function deflateResetKeep(strm) {
        var s;
        if (!strm || !strm.state) {
          return err(strm, Z_STREAM_ERROR);
        }
        strm.total_in = strm.total_out = 0;
        strm.data_type = Z_UNKNOWN;
        s = strm.state;
        s.pending = 0;
        s.pending_out = 0;
        if (s.wrap < 0) {
          s.wrap = -s.wrap;
        }
        s.status = s.wrap ? INIT_STATE : BUSY_STATE;
        strm.adler = s.wrap === 2 ? 0 : 1;
        s.last_flush = Z_NO_FLUSH;
        trees._tr_init(s);
        return Z_OK;
      }
      function deflateReset(strm) {
        var ret = deflateResetKeep(strm);
        if (ret === Z_OK) {
          lm_init(strm.state);
        }
        return ret;
      }
      function deflateSetHeader(strm, head) {
        if (!strm || !strm.state) {
          return Z_STREAM_ERROR;
        }
        if (strm.state.wrap !== 2) {
          return Z_STREAM_ERROR;
        }
        strm.state.gzhead = head;
        return Z_OK;
      }
      function deflateInit2(strm, level, method, windowBits, memLevel, strategy) {
        if (!strm) {
          return Z_STREAM_ERROR;
        }
        var wrap = 1;
        if (level === Z_DEFAULT_COMPRESSION) {
          level = 6;
        }
        if (windowBits < 0) {
          wrap = 0;
          windowBits = -windowBits;
        } else if (windowBits > 15) {
          wrap = 2;
          windowBits -= 16;
        }
        if (memLevel < 1 || memLevel > MAX_MEM_LEVEL || method !== Z_DEFLATED || windowBits < 8 || windowBits > 15 || level < 0 || level > 9 || strategy < 0 || strategy > Z_FIXED) {
          return err(strm, Z_STREAM_ERROR);
        }
        if (windowBits === 8) {
          windowBits = 9;
        }
        var s = new DeflateState();
        strm.state = s;
        s.strm = strm;
        s.wrap = wrap;
        s.gzhead = null;
        s.w_bits = windowBits;
        s.w_size = 1 << s.w_bits;
        s.w_mask = s.w_size - 1;
        s.hash_bits = memLevel + 7;
        s.hash_size = 1 << s.hash_bits;
        s.hash_mask = s.hash_size - 1;
        s.hash_shift = ~~((s.hash_bits + MIN_MATCH - 1) / MIN_MATCH);
        s.window = new utils.Buf8(s.w_size * 2);
        s.head = new utils.Buf16(s.hash_size);
        s.prev = new utils.Buf16(s.w_size);
        s.lit_bufsize = 1 << memLevel + 6;
        s.pending_buf_size = s.lit_bufsize * 4;
        s.pending_buf = new utils.Buf8(s.pending_buf_size);
        s.d_buf = 1 * s.lit_bufsize;
        s.l_buf = (1 + 2) * s.lit_bufsize;
        s.level = level;
        s.strategy = strategy;
        s.method = method;
        return deflateReset(strm);
      }
      function deflateInit(strm, level) {
        return deflateInit2(strm, level, Z_DEFLATED, MAX_WBITS, DEF_MEM_LEVEL, Z_DEFAULT_STRATEGY);
      }
      function deflate(strm, flush) {
        var old_flush, s;
        var beg, val;
        if (!strm || !strm.state || flush > Z_BLOCK || flush < 0) {
          return strm ? err(strm, Z_STREAM_ERROR) : Z_STREAM_ERROR;
        }
        s = strm.state;
        if (!strm.output || !strm.input && strm.avail_in !== 0 || s.status === FINISH_STATE && flush !== Z_FINISH) {
          return err(strm, strm.avail_out === 0 ? Z_BUF_ERROR : Z_STREAM_ERROR);
        }
        s.strm = strm;
        old_flush = s.last_flush;
        s.last_flush = flush;
        if (s.status === INIT_STATE) {
          if (s.wrap === 2) {
            strm.adler = 0;
            put_byte(s, 31);
            put_byte(s, 139);
            put_byte(s, 8);
            if (!s.gzhead) {
              put_byte(s, 0);
              put_byte(s, 0);
              put_byte(s, 0);
              put_byte(s, 0);
              put_byte(s, 0);
              put_byte(s, s.level === 9 ? 2 : s.strategy >= Z_HUFFMAN_ONLY || s.level < 2 ? 4 : 0);
              put_byte(s, OS_CODE);
              s.status = BUSY_STATE;
            } else {
              put_byte(
                s,
                (s.gzhead.text ? 1 : 0) + (s.gzhead.hcrc ? 2 : 0) + (!s.gzhead.extra ? 0 : 4) + (!s.gzhead.name ? 0 : 8) + (!s.gzhead.comment ? 0 : 16)
              );
              put_byte(s, s.gzhead.time & 255);
              put_byte(s, s.gzhead.time >> 8 & 255);
              put_byte(s, s.gzhead.time >> 16 & 255);
              put_byte(s, s.gzhead.time >> 24 & 255);
              put_byte(s, s.level === 9 ? 2 : s.strategy >= Z_HUFFMAN_ONLY || s.level < 2 ? 4 : 0);
              put_byte(s, s.gzhead.os & 255);
              if (s.gzhead.extra && s.gzhead.extra.length) {
                put_byte(s, s.gzhead.extra.length & 255);
                put_byte(s, s.gzhead.extra.length >> 8 & 255);
              }
              if (s.gzhead.hcrc) {
                strm.adler = crc323(strm.adler, s.pending_buf, s.pending, 0);
              }
              s.gzindex = 0;
              s.status = EXTRA_STATE;
            }
          } else {
            var header = Z_DEFLATED + (s.w_bits - 8 << 4) << 8;
            var level_flags = -1;
            if (s.strategy >= Z_HUFFMAN_ONLY || s.level < 2) {
              level_flags = 0;
            } else if (s.level < 6) {
              level_flags = 1;
            } else if (s.level === 6) {
              level_flags = 2;
            } else {
              level_flags = 3;
            }
            header |= level_flags << 6;
            if (s.strstart !== 0) {
              header |= PRESET_DICT;
            }
            header += 31 - header % 31;
            s.status = BUSY_STATE;
            putShortMSB(s, header);
            if (s.strstart !== 0) {
              putShortMSB(s, strm.adler >>> 16);
              putShortMSB(s, strm.adler & 65535);
            }
            strm.adler = 1;
          }
        }
        if (s.status === EXTRA_STATE) {
          if (s.gzhead.extra) {
            beg = s.pending;
            while (s.gzindex < (s.gzhead.extra.length & 65535)) {
              if (s.pending === s.pending_buf_size) {
                if (s.gzhead.hcrc && s.pending > beg) {
                  strm.adler = crc323(strm.adler, s.pending_buf, s.pending - beg, beg);
                }
                flush_pending(strm);
                beg = s.pending;
                if (s.pending === s.pending_buf_size) {
                  break;
                }
              }
              put_byte(s, s.gzhead.extra[s.gzindex] & 255);
              s.gzindex++;
            }
            if (s.gzhead.hcrc && s.pending > beg) {
              strm.adler = crc323(strm.adler, s.pending_buf, s.pending - beg, beg);
            }
            if (s.gzindex === s.gzhead.extra.length) {
              s.gzindex = 0;
              s.status = NAME_STATE;
            }
          } else {
            s.status = NAME_STATE;
          }
        }
        if (s.status === NAME_STATE) {
          if (s.gzhead.name) {
            beg = s.pending;
            do {
              if (s.pending === s.pending_buf_size) {
                if (s.gzhead.hcrc && s.pending > beg) {
                  strm.adler = crc323(strm.adler, s.pending_buf, s.pending - beg, beg);
                }
                flush_pending(strm);
                beg = s.pending;
                if (s.pending === s.pending_buf_size) {
                  val = 1;
                  break;
                }
              }
              if (s.gzindex < s.gzhead.name.length) {
                val = s.gzhead.name.charCodeAt(s.gzindex++) & 255;
              } else {
                val = 0;
              }
              put_byte(s, val);
            } while (val !== 0);
            if (s.gzhead.hcrc && s.pending > beg) {
              strm.adler = crc323(strm.adler, s.pending_buf, s.pending - beg, beg);
            }
            if (val === 0) {
              s.gzindex = 0;
              s.status = COMMENT_STATE;
            }
          } else {
            s.status = COMMENT_STATE;
          }
        }
        if (s.status === COMMENT_STATE) {
          if (s.gzhead.comment) {
            beg = s.pending;
            do {
              if (s.pending === s.pending_buf_size) {
                if (s.gzhead.hcrc && s.pending > beg) {
                  strm.adler = crc323(strm.adler, s.pending_buf, s.pending - beg, beg);
                }
                flush_pending(strm);
                beg = s.pending;
                if (s.pending === s.pending_buf_size) {
                  val = 1;
                  break;
                }
              }
              if (s.gzindex < s.gzhead.comment.length) {
                val = s.gzhead.comment.charCodeAt(s.gzindex++) & 255;
              } else {
                val = 0;
              }
              put_byte(s, val);
            } while (val !== 0);
            if (s.gzhead.hcrc && s.pending > beg) {
              strm.adler = crc323(strm.adler, s.pending_buf, s.pending - beg, beg);
            }
            if (val === 0) {
              s.status = HCRC_STATE;
            }
          } else {
            s.status = HCRC_STATE;
          }
        }
        if (s.status === HCRC_STATE) {
          if (s.gzhead.hcrc) {
            if (s.pending + 2 > s.pending_buf_size) {
              flush_pending(strm);
            }
            if (s.pending + 2 <= s.pending_buf_size) {
              put_byte(s, strm.adler & 255);
              put_byte(s, strm.adler >> 8 & 255);
              strm.adler = 0;
              s.status = BUSY_STATE;
            }
          } else {
            s.status = BUSY_STATE;
          }
        }
        if (s.pending !== 0) {
          flush_pending(strm);
          if (strm.avail_out === 0) {
            s.last_flush = -1;
            return Z_OK;
          }
        } else if (strm.avail_in === 0 && rank(flush) <= rank(old_flush) && flush !== Z_FINISH) {
          return err(strm, Z_BUF_ERROR);
        }
        if (s.status === FINISH_STATE && strm.avail_in !== 0) {
          return err(strm, Z_BUF_ERROR);
        }
        if (strm.avail_in !== 0 || s.lookahead !== 0 || flush !== Z_NO_FLUSH && s.status !== FINISH_STATE) {
          var bstate = s.strategy === Z_HUFFMAN_ONLY ? deflate_huff(s, flush) : s.strategy === Z_RLE ? deflate_rle(s, flush) : configuration_table[s.level].func(s, flush);
          if (bstate === BS_FINISH_STARTED || bstate === BS_FINISH_DONE) {
            s.status = FINISH_STATE;
          }
          if (bstate === BS_NEED_MORE || bstate === BS_FINISH_STARTED) {
            if (strm.avail_out === 0) {
              s.last_flush = -1;
            }
            return Z_OK;
          }
          if (bstate === BS_BLOCK_DONE) {
            if (flush === Z_PARTIAL_FLUSH) {
              trees._tr_align(s);
            } else if (flush !== Z_BLOCK) {
              trees._tr_stored_block(s, 0, 0, false);
              if (flush === Z_FULL_FLUSH) {
                zero(s.head);
                if (s.lookahead === 0) {
                  s.strstart = 0;
                  s.block_start = 0;
                  s.insert = 0;
                }
              }
            }
            flush_pending(strm);
            if (strm.avail_out === 0) {
              s.last_flush = -1;
              return Z_OK;
            }
          }
        }
        if (flush !== Z_FINISH) {
          return Z_OK;
        }
        if (s.wrap <= 0) {
          return Z_STREAM_END;
        }
        if (s.wrap === 2) {
          put_byte(s, strm.adler & 255);
          put_byte(s, strm.adler >> 8 & 255);
          put_byte(s, strm.adler >> 16 & 255);
          put_byte(s, strm.adler >> 24 & 255);
          put_byte(s, strm.total_in & 255);
          put_byte(s, strm.total_in >> 8 & 255);
          put_byte(s, strm.total_in >> 16 & 255);
          put_byte(s, strm.total_in >> 24 & 255);
        } else {
          putShortMSB(s, strm.adler >>> 16);
          putShortMSB(s, strm.adler & 65535);
        }
        flush_pending(strm);
        if (s.wrap > 0) {
          s.wrap = -s.wrap;
        }
        return s.pending !== 0 ? Z_OK : Z_STREAM_END;
      }
      function deflateEnd(strm) {
        var status;
        if (!strm || !strm.state) {
          return Z_STREAM_ERROR;
        }
        status = strm.state.status;
        if (status !== INIT_STATE && status !== EXTRA_STATE && status !== NAME_STATE && status !== COMMENT_STATE && status !== HCRC_STATE && status !== BUSY_STATE && status !== FINISH_STATE) {
          return err(strm, Z_STREAM_ERROR);
        }
        strm.state = null;
        return status === BUSY_STATE ? err(strm, Z_DATA_ERROR) : Z_OK;
      }
      function deflateSetDictionary(strm, dictionary) {
        var dictLength = dictionary.length;
        var s;
        var str, n;
        var wrap;
        var avail;
        var next;
        var input;
        var tmpDict;
        if (!strm || !strm.state) {
          return Z_STREAM_ERROR;
        }
        s = strm.state;
        wrap = s.wrap;
        if (wrap === 2 || wrap === 1 && s.status !== INIT_STATE || s.lookahead) {
          return Z_STREAM_ERROR;
        }
        if (wrap === 1) {
          strm.adler = adler32(strm.adler, dictionary, dictLength, 0);
        }
        s.wrap = 0;
        if (dictLength >= s.w_size) {
          if (wrap === 0) {
            zero(s.head);
            s.strstart = 0;
            s.block_start = 0;
            s.insert = 0;
          }
          tmpDict = new utils.Buf8(s.w_size);
          utils.arraySet(tmpDict, dictionary, dictLength - s.w_size, s.w_size, 0);
          dictionary = tmpDict;
          dictLength = s.w_size;
        }
        avail = strm.avail_in;
        next = strm.next_in;
        input = strm.input;
        strm.avail_in = dictLength;
        strm.next_in = 0;
        strm.input = dictionary;
        fill_window(s);
        while (s.lookahead >= MIN_MATCH) {
          str = s.strstart;
          n = s.lookahead - (MIN_MATCH - 1);
          do {
            s.ins_h = (s.ins_h << s.hash_shift ^ s.window[str + MIN_MATCH - 1]) & s.hash_mask;
            s.prev[str & s.w_mask] = s.head[s.ins_h];
            s.head[s.ins_h] = str;
            str++;
          } while (--n);
          s.strstart = str;
          s.lookahead = MIN_MATCH - 1;
          fill_window(s);
        }
        s.strstart += s.lookahead;
        s.block_start = s.strstart;
        s.insert = s.lookahead;
        s.lookahead = 0;
        s.match_length = s.prev_length = MIN_MATCH - 1;
        s.match_available = 0;
        strm.next_in = next;
        strm.input = input;
        strm.avail_in = avail;
        s.wrap = wrap;
        return Z_OK;
      }
      exports.deflateInit = deflateInit;
      exports.deflateInit2 = deflateInit2;
      exports.deflateReset = deflateReset;
      exports.deflateResetKeep = deflateResetKeep;
      exports.deflateSetHeader = deflateSetHeader;
      exports.deflate = deflate;
      exports.deflateEnd = deflateEnd;
      exports.deflateSetDictionary = deflateSetDictionary;
      exports.deflateInfo = "pako deflate (from Nodeca project)";
    }
  });

  // ../../../../../opt/npm-tools/node_modules/pako/lib/utils/strings.js
  var require_strings = __commonJS({
    "../../../../../opt/npm-tools/node_modules/pako/lib/utils/strings.js"(exports) {
      "use strict";
      var utils = require_common();
      var STR_APPLY_OK = true;
      var STR_APPLY_UIA_OK = true;
      try {
        String.fromCharCode.apply(null, [0]);
      } catch (__) {
        STR_APPLY_OK = false;
      }
      try {
        String.fromCharCode.apply(null, new Uint8Array(1));
      } catch (__) {
        STR_APPLY_UIA_OK = false;
      }
      var _utf8len = new utils.Buf8(256);
      for (q = 0; q < 256; q++) {
        _utf8len[q] = q >= 252 ? 6 : q >= 248 ? 5 : q >= 240 ? 4 : q >= 224 ? 3 : q >= 192 ? 2 : 1;
      }
      var q;
      _utf8len[254] = _utf8len[254] = 1;
      exports.string2buf = function(str) {
        var buf, c, c2, m_pos, i, str_len = str.length, buf_len = 0;
        for (m_pos = 0; m_pos < str_len; m_pos++) {
          c = str.charCodeAt(m_pos);
          if ((c & 64512) === 55296 && m_pos + 1 < str_len) {
            c2 = str.charCodeAt(m_pos + 1);
            if ((c2 & 64512) === 56320) {
              c = 65536 + (c - 55296 << 10) + (c2 - 56320);
              m_pos++;
            }
          }
          buf_len += c < 128 ? 1 : c < 2048 ? 2 : c < 65536 ? 3 : 4;
        }
        buf = new utils.Buf8(buf_len);
        for (i = 0, m_pos = 0; i < buf_len; m_pos++) {
          c = str.charCodeAt(m_pos);
          if ((c & 64512) === 55296 && m_pos + 1 < str_len) {
            c2 = str.charCodeAt(m_pos + 1);
            if ((c2 & 64512) === 56320) {
              c = 65536 + (c - 55296 << 10) + (c2 - 56320);
              m_pos++;
            }
          }
          if (c < 128) {
            buf[i++] = c;
          } else if (c < 2048) {
            buf[i++] = 192 | c >>> 6;
            buf[i++] = 128 | c & 63;
          } else if (c < 65536) {
            buf[i++] = 224 | c >>> 12;
            buf[i++] = 128 | c >>> 6 & 63;
            buf[i++] = 128 | c & 63;
          } else {
            buf[i++] = 240 | c >>> 18;
            buf[i++] = 128 | c >>> 12 & 63;
            buf[i++] = 128 | c >>> 6 & 63;
            buf[i++] = 128 | c & 63;
          }
        }
        return buf;
      };
      function buf2binstring(buf, len) {
        if (len < 65534) {
          if (buf.subarray && STR_APPLY_UIA_OK || !buf.subarray && STR_APPLY_OK) {
            return String.fromCharCode.apply(null, utils.shrinkBuf(buf, len));
          }
        }
        var result = "";
        for (var i = 0; i < len; i++) {
          result += String.fromCharCode(buf[i]);
        }
        return result;
      }
      exports.buf2binstring = function(buf) {
        return buf2binstring(buf, buf.length);
      };
      exports.binstring2buf = function(str) {
        var buf = new utils.Buf8(str.length);
        for (var i = 0, len = buf.length; i < len; i++) {
          buf[i] = str.charCodeAt(i);
        }
        return buf;
      };
      exports.buf2string = function(buf, max) {
        var i, out, c, c_len;
        var len = max || buf.length;
        var utf16buf = new Array(len * 2);
        for (out = 0, i = 0; i < len; ) {
          c = buf[i++];
          if (c < 128) {
            utf16buf[out++] = c;
            continue;
          }
          c_len = _utf8len[c];
          if (c_len > 4) {
            utf16buf[out++] = 65533;
            i += c_len - 1;
            continue;
          }
          c &= c_len === 2 ? 31 : c_len === 3 ? 15 : 7;
          while (c_len > 1 && i < len) {
            c = c << 6 | buf[i++] & 63;
            c_len--;
          }
          if (c_len > 1) {
            utf16buf[out++] = 65533;
            continue;
          }
          if (c < 65536) {
            utf16buf[out++] = c;
          } else {
            c -= 65536;
            utf16buf[out++] = 55296 | c >> 10 & 1023;
            utf16buf[out++] = 56320 | c & 1023;
          }
        }
        return buf2binstring(utf16buf, out);
      };
      exports.utf8border = function(buf, max) {
        var pos;
        max = max || buf.length;
        if (max > buf.length) {
          max = buf.length;
        }
        pos = max - 1;
        while (pos >= 0 && (buf[pos] & 192) === 128) {
          pos--;
        }
        if (pos < 0) {
          return max;
        }
        if (pos === 0) {
          return max;
        }
        return pos + _utf8len[buf[pos]] > max ? pos : max;
      };
    }
  });

  // ../../../../../opt/npm-tools/node_modules/pako/lib/zlib/zstream.js
  var require_zstream = __commonJS({
    "../../../../../opt/npm-tools/node_modules/pako/lib/zlib/zstream.js"(exports, module) {
      "use strict";
      function ZStream() {
        this.input = null;
        this.next_in = 0;
        this.avail_in = 0;
        this.total_in = 0;
        this.output = null;
        this.next_out = 0;
        this.avail_out = 0;
        this.total_out = 0;
        this.msg = "";
        this.state = null;
        this.data_type = 2;
        this.adler = 0;
      }
      module.exports = ZStream;
    }
  });

  // ../../../../../opt/npm-tools/node_modules/pako/lib/deflate.js
  var require_deflate2 = __commonJS({
    "../../../../../opt/npm-tools/node_modules/pako/lib/deflate.js"(exports) {
      "use strict";
      var zlib_deflate = require_deflate();
      var utils = require_common();
      var strings = require_strings();
      var msg = require_messages();
      var ZStream = require_zstream();
      var toString = Object.prototype.toString;
      var Z_NO_FLUSH = 0;
      var Z_FINISH = 4;
      var Z_OK = 0;
      var Z_STREAM_END = 1;
      var Z_SYNC_FLUSH = 2;
      var Z_DEFAULT_COMPRESSION = -1;
      var Z_DEFAULT_STRATEGY = 0;
      var Z_DEFLATED = 8;
      function Deflate(options) {
        if (!(this instanceof Deflate)) return new Deflate(options);
        this.options = utils.assign({
          level: Z_DEFAULT_COMPRESSION,
          method: Z_DEFLATED,
          chunkSize: 16384,
          windowBits: 15,
          memLevel: 8,
          strategy: Z_DEFAULT_STRATEGY,
          to: ""
        }, options || {});
        var opt = this.options;
        if (opt.raw && opt.windowBits > 0) {
          opt.windowBits = -opt.windowBits;
        } else if (opt.gzip && opt.windowBits > 0 && opt.windowBits < 16) {
          opt.windowBits += 16;
        }
        this.err = 0;
        this.msg = "";
        this.ended = false;
        this.chunks = [];
        this.strm = new ZStream();
        this.strm.avail_out = 0;
        var status = zlib_deflate.deflateInit2(
          this.strm,
          opt.level,
          opt.method,
          opt.windowBits,
          opt.memLevel,
          opt.strategy
        );
        if (status !== Z_OK) {
          throw new Error(msg[status]);
        }
        if (opt.header) {
          zlib_deflate.deflateSetHeader(this.strm, opt.header);
        }
        if (opt.dictionary) {
          var dict;
          if (typeof opt.dictionary === "string") {
            dict = strings.string2buf(opt.dictionary);
          } else if (toString.call(opt.dictionary) === "[object ArrayBuffer]") {
            dict = new Uint8Array(opt.dictionary);
          } else {
            dict = opt.dictionary;
          }
          status = zlib_deflate.deflateSetDictionary(this.strm, dict);
          if (status !== Z_OK) {
            throw new Error(msg[status]);
          }
          this._dict_set = true;
        }
      }
      Deflate.prototype.push = function(data, mode) {
        var strm = this.strm;
        var chunkSize = this.options.chunkSize;
        var status, _mode;
        if (this.ended) {
          return false;
        }
        _mode = mode === ~~mode ? mode : mode === true ? Z_FINISH : Z_NO_FLUSH;
        if (typeof data === "string") {
          strm.input = strings.string2buf(data);
        } else if (toString.call(data) === "[object ArrayBuffer]") {
          strm.input = new Uint8Array(data);
        } else {
          strm.input = data;
        }
        strm.next_in = 0;
        strm.avail_in = strm.input.length;
        do {
          if (strm.avail_out === 0) {
            strm.output = new utils.Buf8(chunkSize);
            strm.next_out = 0;
            strm.avail_out = chunkSize;
          }
          status = zlib_deflate.deflate(strm, _mode);
          if (status !== Z_STREAM_END && status !== Z_OK) {
            this.onEnd(status);
            this.ended = true;
            return false;
          }
          if (strm.avail_out === 0 || strm.avail_in === 0 && (_mode === Z_FINISH || _mode === Z_SYNC_FLUSH)) {
            if (this.options.to === "string") {
              this.onData(strings.buf2binstring(utils.shrinkBuf(strm.output, strm.next_out)));
            } else {
              this.onData(utils.shrinkBuf(strm.output, strm.next_out));
            }
          }
        } while ((strm.avail_in > 0 || strm.avail_out === 0) && status !== Z_STREAM_END);
        if (_mode === Z_FINISH) {
          status = zlib_deflate.deflateEnd(this.strm);
          this.onEnd(status);
          this.ended = true;
          return status === Z_OK;
        }
        if (_mode === Z_SYNC_FLUSH) {
          this.onEnd(Z_OK);
          strm.avail_out = 0;
          return true;
        }
        return true;
      };
      Deflate.prototype.onData = function(chunk) {
        this.chunks.push(chunk);
      };
      Deflate.prototype.onEnd = function(status) {
        if (status === Z_OK) {
          if (this.options.to === "string") {
            this.result = this.chunks.join("");
          } else {
            this.result = utils.flattenChunks(this.chunks);
          }
        }
        this.chunks = [];
        this.err = status;
        this.msg = this.strm.msg;
      };
      function deflate(input, options) {
        var deflator = new Deflate(options);
        deflator.push(input, true);
        if (deflator.err) {
          throw deflator.msg || msg[deflator.err];
        }
        return deflator.result;
      }
      function deflateRaw(input, options) {
        options = options || {};
        options.raw = true;
        return deflate(input, options);
      }
      function gzip(input, options) {
        options = options || {};
        options.gzip = true;
        return deflate(input, options);
      }
      exports.Deflate = Deflate;
      exports.deflate = deflate;
      exports.deflateRaw = deflateRaw;
      exports.gzip = gzip;
    }
  });

  // ../../../../../opt/npm-tools/node_modules/pako/lib/zlib/inffast.js
  var require_inffast = __commonJS({
    "../../../../../opt/npm-tools/node_modules/pako/lib/zlib/inffast.js"(exports, module) {
      "use strict";
      var BAD = 30;
      var TYPE = 12;
      module.exports = function inflate_fast(strm, start) {
        var state;
        var _in;
        var last;
        var _out;
        var beg;
        var end;
        var dmax;
        var wsize;
        var whave;
        var wnext;
        var s_window;
        var hold;
        var bits;
        var lcode;
        var dcode;
        var lmask;
        var dmask;
        var here;
        var op;
        var len;
        var dist;
        var from;
        var from_source;
        var input, output;
        state = strm.state;
        _in = strm.next_in;
        input = strm.input;
        last = _in + (strm.avail_in - 5);
        _out = strm.next_out;
        output = strm.output;
        beg = _out - (start - strm.avail_out);
        end = _out + (strm.avail_out - 257);
        dmax = state.dmax;
        wsize = state.wsize;
        whave = state.whave;
        wnext = state.wnext;
        s_window = state.window;
        hold = state.hold;
        bits = state.bits;
        lcode = state.lencode;
        dcode = state.distcode;
        lmask = (1 << state.lenbits) - 1;
        dmask = (1 << state.distbits) - 1;
        top:
          do {
            if (bits < 15) {
              hold += input[_in++] << bits;
              bits += 8;
              hold += input[_in++] << bits;
              bits += 8;
            }
            here = lcode[hold & lmask];
            dolen:
              for (; ; ) {
                op = here >>> 24;
                hold >>>= op;
                bits -= op;
                op = here >>> 16 & 255;
                if (op === 0) {
                  output[_out++] = here & 65535;
                } else if (op & 16) {
                  len = here & 65535;
                  op &= 15;
                  if (op) {
                    if (bits < op) {
                      hold += input[_in++] << bits;
                      bits += 8;
                    }
                    len += hold & (1 << op) - 1;
                    hold >>>= op;
                    bits -= op;
                  }
                  if (bits < 15) {
                    hold += input[_in++] << bits;
                    bits += 8;
                    hold += input[_in++] << bits;
                    bits += 8;
                  }
                  here = dcode[hold & dmask];
                  dodist:
                    for (; ; ) {
                      op = here >>> 24;
                      hold >>>= op;
                      bits -= op;
                      op = here >>> 16 & 255;
                      if (op & 16) {
                        dist = here & 65535;
                        op &= 15;
                        if (bits < op) {
                          hold += input[_in++] << bits;
                          bits += 8;
                          if (bits < op) {
                            hold += input[_in++] << bits;
                            bits += 8;
                          }
                        }
                        dist += hold & (1 << op) - 1;
                        if (dist > dmax) {
                          strm.msg = "invalid distance too far back";
                          state.mode = BAD;
                          break top;
                        }
                        hold >>>= op;
                        bits -= op;
                        op = _out - beg;
                        if (dist > op) {
                          op = dist - op;
                          if (op > whave) {
                            if (state.sane) {
                              strm.msg = "invalid distance too far back";
                              state.mode = BAD;
                              break top;
                            }
                          }
                          from = 0;
                          from_source = s_window;
                          if (wnext === 0) {
                            from += wsize - op;
                            if (op < len) {
                              len -= op;
                              do {
                                output[_out++] = s_window[from++];
                              } while (--op);
                              from = _out - dist;
                              from_source = output;
                            }
                          } else if (wnext < op) {
                            from += wsize + wnext - op;
                            op -= wnext;
                            if (op < len) {
                              len -= op;
                              do {
                                output[_out++] = s_window[from++];
                              } while (--op);
                              from = 0;
                              if (wnext < len) {
                                op = wnext;
                                len -= op;
                                do {
                                  output[_out++] = s_window[from++];
                                } while (--op);
                                from = _out - dist;
                                from_source = output;
                              }
                            }
                          } else {
                            from += wnext - op;
                            if (op < len) {
                              len -= op;
                              do {
                                output[_out++] = s_window[from++];
                              } while (--op);
                              from = _out - dist;
                              from_source = output;
                            }
                          }
                          while (len > 2) {
                            output[_out++] = from_source[from++];
                            output[_out++] = from_source[from++];
                            output[_out++] = from_source[from++];
                            len -= 3;
                          }
                          if (len) {
                            output[_out++] = from_source[from++];
                            if (len > 1) {
                              output[_out++] = from_source[from++];
                            }
                          }
                        } else {
                          from = _out - dist;
                          do {
                            output[_out++] = output[from++];
                            output[_out++] = output[from++];
                            output[_out++] = output[from++];
                            len -= 3;
                          } while (len > 2);
                          if (len) {
                            output[_out++] = output[from++];
                            if (len > 1) {
                              output[_out++] = output[from++];
                            }
                          }
                        }
                      } else if ((op & 64) === 0) {
                        here = dcode[(here & 65535) + (hold & (1 << op) - 1)];
                        continue dodist;
                      } else {
                        strm.msg = "invalid distance code";
                        state.mode = BAD;
                        break top;
                      }
                      break;
                    }
                } else if ((op & 64) === 0) {
                  here = lcode[(here & 65535) + (hold & (1 << op) - 1)];
                  continue dolen;
                } else if (op & 32) {
                  state.mode = TYPE;
                  break top;
                } else {
                  strm.msg = "invalid literal/length code";
                  state.mode = BAD;
                  break top;
                }
                break;
              }
          } while (_in < last && _out < end);
        len = bits >> 3;
        _in -= len;
        bits -= len << 3;
        hold &= (1 << bits) - 1;
        strm.next_in = _in;
        strm.next_out = _out;
        strm.avail_in = _in < last ? 5 + (last - _in) : 5 - (_in - last);
        strm.avail_out = _out < end ? 257 + (end - _out) : 257 - (_out - end);
        state.hold = hold;
        state.bits = bits;
        return;
      };
    }
  });

  // ../../../../../opt/npm-tools/node_modules/pako/lib/zlib/inftrees.js
  var require_inftrees = __commonJS({
    "../../../../../opt/npm-tools/node_modules/pako/lib/zlib/inftrees.js"(exports, module) {
      "use strict";
      var utils = require_common();
      var MAXBITS = 15;
      var ENOUGH_LENS = 852;
      var ENOUGH_DISTS = 592;
      var CODES2 = 0;
      var LENS = 1;
      var DISTS = 2;
      var lbase = [
        /* Length codes 257..285 base */
        3,
        4,
        5,
        6,
        7,
        8,
        9,
        10,
        11,
        13,
        15,
        17,
        19,
        23,
        27,
        31,
        35,
        43,
        51,
        59,
        67,
        83,
        99,
        115,
        131,
        163,
        195,
        227,
        258,
        0,
        0
      ];
      var lext = [
        /* Length codes 257..285 extra */
        16,
        16,
        16,
        16,
        16,
        16,
        16,
        16,
        17,
        17,
        17,
        17,
        18,
        18,
        18,
        18,
        19,
        19,
        19,
        19,
        20,
        20,
        20,
        20,
        21,
        21,
        21,
        21,
        16,
        72,
        78
      ];
      var dbase = [
        /* Distance codes 0..29 base */
        1,
        2,
        3,
        4,
        5,
        7,
        9,
        13,
        17,
        25,
        33,
        49,
        65,
        97,
        129,
        193,
        257,
        385,
        513,
        769,
        1025,
        1537,
        2049,
        3073,
        4097,
        6145,
        8193,
        12289,
        16385,
        24577,
        0,
        0
      ];
      var dext = [
        /* Distance codes 0..29 extra */
        16,
        16,
        16,
        16,
        17,
        17,
        18,
        18,
        19,
        19,
        20,
        20,
        21,
        21,
        22,
        22,
        23,
        23,
        24,
        24,
        25,
        25,
        26,
        26,
        27,
        27,
        28,
        28,
        29,
        29,
        64,
        64
      ];
      module.exports = function inflate_table(type, lens, lens_index, codes, table, table_index, work, opts) {
        var bits = opts.bits;
        var len = 0;
        var sym = 0;
        var min = 0, max = 0;
        var root = 0;
        var curr = 0;
        var drop = 0;
        var left = 0;
        var used = 0;
        var huff = 0;
        var incr;
        var fill2;
        var low;
        var mask;
        var next;
        var base = null;
        var base_index = 0;
        var end;
        var count = new utils.Buf16(MAXBITS + 1);
        var offs = new utils.Buf16(MAXBITS + 1);
        var extra = null;
        var extra_index = 0;
        var here_bits, here_op, here_val;
        for (len = 0; len <= MAXBITS; len++) {
          count[len] = 0;
        }
        for (sym = 0; sym < codes; sym++) {
          count[lens[lens_index + sym]]++;
        }
        root = bits;
        for (max = MAXBITS; max >= 1; max--) {
          if (count[max] !== 0) {
            break;
          }
        }
        if (root > max) {
          root = max;
        }
        if (max === 0) {
          table[table_index++] = 1 << 24 | 64 << 16 | 0;
          table[table_index++] = 1 << 24 | 64 << 16 | 0;
          opts.bits = 1;
          return 0;
        }
        for (min = 1; min < max; min++) {
          if (count[min] !== 0) {
            break;
          }
        }
        if (root < min) {
          root = min;
        }
        left = 1;
        for (len = 1; len <= MAXBITS; len++) {
          left <<= 1;
          left -= count[len];
          if (left < 0) {
            return -1;
          }
        }
        if (left > 0 && (type === CODES2 || max !== 1)) {
          return -1;
        }
        offs[1] = 0;
        for (len = 1; len < MAXBITS; len++) {
          offs[len + 1] = offs[len] + count[len];
        }
        for (sym = 0; sym < codes; sym++) {
          if (lens[lens_index + sym] !== 0) {
            work[offs[lens[lens_index + sym]]++] = sym;
          }
        }
        if (type === CODES2) {
          base = extra = work;
          end = 19;
        } else if (type === LENS) {
          base = lbase;
          base_index -= 257;
          extra = lext;
          extra_index -= 257;
          end = 256;
        } else {
          base = dbase;
          extra = dext;
          end = -1;
        }
        huff = 0;
        sym = 0;
        len = min;
        next = table_index;
        curr = root;
        drop = 0;
        low = -1;
        used = 1 << root;
        mask = used - 1;
        if (type === LENS && used > ENOUGH_LENS || type === DISTS && used > ENOUGH_DISTS) {
          return 1;
        }
        for (; ; ) {
          here_bits = len - drop;
          if (work[sym] < end) {
            here_op = 0;
            here_val = work[sym];
          } else if (work[sym] > end) {
            here_op = extra[extra_index + work[sym]];
            here_val = base[base_index + work[sym]];
          } else {
            here_op = 32 + 64;
            here_val = 0;
          }
          incr = 1 << len - drop;
          fill2 = 1 << curr;
          min = fill2;
          do {
            fill2 -= incr;
            table[next + (huff >> drop) + fill2] = here_bits << 24 | here_op << 16 | here_val | 0;
          } while (fill2 !== 0);
          incr = 1 << len - 1;
          while (huff & incr) {
            incr >>= 1;
          }
          if (incr !== 0) {
            huff &= incr - 1;
            huff += incr;
          } else {
            huff = 0;
          }
          sym++;
          if (--count[len] === 0) {
            if (len === max) {
              break;
            }
            len = lens[lens_index + work[sym]];
          }
          if (len > root && (huff & mask) !== low) {
            if (drop === 0) {
              drop = root;
            }
            next += min;
            curr = len - drop;
            left = 1 << curr;
            while (curr + drop < max) {
              left -= count[curr + drop];
              if (left <= 0) {
                break;
              }
              curr++;
              left <<= 1;
            }
            used += 1 << curr;
            if (type === LENS && used > ENOUGH_LENS || type === DISTS && used > ENOUGH_DISTS) {
              return 1;
            }
            low = huff & mask;
            table[low] = root << 24 | curr << 16 | next - table_index | 0;
          }
        }
        if (huff !== 0) {
          table[next + huff] = len - drop << 24 | 64 << 16 | 0;
        }
        opts.bits = root;
        return 0;
      };
    }
  });

  // ../../../../../opt/npm-tools/node_modules/pako/lib/zlib/inflate.js
  var require_inflate = __commonJS({
    "../../../../../opt/npm-tools/node_modules/pako/lib/zlib/inflate.js"(exports) {
      "use strict";
      var utils = require_common();
      var adler32 = require_adler32();
      var crc323 = require_crc32();
      var inflate_fast = require_inffast();
      var inflate_table = require_inftrees();
      var CODES2 = 0;
      var LENS = 1;
      var DISTS = 2;
      var Z_FINISH = 4;
      var Z_BLOCK = 5;
      var Z_TREES = 6;
      var Z_OK = 0;
      var Z_STREAM_END = 1;
      var Z_NEED_DICT = 2;
      var Z_STREAM_ERROR = -2;
      var Z_DATA_ERROR = -3;
      var Z_MEM_ERROR = -4;
      var Z_BUF_ERROR = -5;
      var Z_DEFLATED = 8;
      var HEAD2 = 1;
      var FLAGS = 2;
      var TIME = 3;
      var OS = 4;
      var EXLEN = 5;
      var EXTRA = 6;
      var NAME = 7;
      var COMMENT = 8;
      var HCRC = 9;
      var DICTID = 10;
      var DICT = 11;
      var TYPE = 12;
      var TYPEDO = 13;
      var STORED = 14;
      var COPY_ = 15;
      var COPY = 16;
      var TABLE = 17;
      var LENLENS = 18;
      var CODELENS = 19;
      var LEN_ = 20;
      var LEN = 21;
      var LENEXT = 22;
      var DIST = 23;
      var DISTEXT = 24;
      var MATCH = 25;
      var LIT = 26;
      var CHECK = 27;
      var LENGTH = 28;
      var DONE = 29;
      var BAD = 30;
      var MEM = 31;
      var SYNC = 32;
      var ENOUGH_LENS = 852;
      var ENOUGH_DISTS = 592;
      var MAX_WBITS = 15;
      var DEF_WBITS = MAX_WBITS;
      function zswap32(q) {
        return (q >>> 24 & 255) + (q >>> 8 & 65280) + ((q & 65280) << 8) + ((q & 255) << 24);
      }
      function InflateState() {
        this.mode = 0;
        this.last = false;
        this.wrap = 0;
        this.havedict = false;
        this.flags = 0;
        this.dmax = 0;
        this.check = 0;
        this.total = 0;
        this.head = null;
        this.wbits = 0;
        this.wsize = 0;
        this.whave = 0;
        this.wnext = 0;
        this.window = null;
        this.hold = 0;
        this.bits = 0;
        this.length = 0;
        this.offset = 0;
        this.extra = 0;
        this.lencode = null;
        this.distcode = null;
        this.lenbits = 0;
        this.distbits = 0;
        this.ncode = 0;
        this.nlen = 0;
        this.ndist = 0;
        this.have = 0;
        this.next = null;
        this.lens = new utils.Buf16(320);
        this.work = new utils.Buf16(288);
        this.lendyn = null;
        this.distdyn = null;
        this.sane = 0;
        this.back = 0;
        this.was = 0;
      }
      function inflateResetKeep(strm) {
        var state;
        if (!strm || !strm.state) {
          return Z_STREAM_ERROR;
        }
        state = strm.state;
        strm.total_in = strm.total_out = state.total = 0;
        strm.msg = "";
        if (state.wrap) {
          strm.adler = state.wrap & 1;
        }
        state.mode = HEAD2;
        state.last = 0;
        state.havedict = 0;
        state.dmax = 32768;
        state.head = null;
        state.hold = 0;
        state.bits = 0;
        state.lencode = state.lendyn = new utils.Buf32(ENOUGH_LENS);
        state.distcode = state.distdyn = new utils.Buf32(ENOUGH_DISTS);
        state.sane = 1;
        state.back = -1;
        return Z_OK;
      }
      function inflateReset(strm) {
        var state;
        if (!strm || !strm.state) {
          return Z_STREAM_ERROR;
        }
        state = strm.state;
        state.wsize = 0;
        state.whave = 0;
        state.wnext = 0;
        return inflateResetKeep(strm);
      }
      function inflateReset2(strm, windowBits) {
        var wrap;
        var state;
        if (!strm || !strm.state) {
          return Z_STREAM_ERROR;
        }
        state = strm.state;
        if (windowBits < 0) {
          wrap = 0;
          windowBits = -windowBits;
        } else {
          wrap = (windowBits >> 4) + 1;
          if (windowBits < 48) {
            windowBits &= 15;
          }
        }
        if (windowBits && (windowBits < 8 || windowBits > 15)) {
          return Z_STREAM_ERROR;
        }
        if (state.window !== null && state.wbits !== windowBits) {
          state.window = null;
        }
        state.wrap = wrap;
        state.wbits = windowBits;
        return inflateReset(strm);
      }
      function inflateInit2(strm, windowBits) {
        var ret;
        var state;
        if (!strm) {
          return Z_STREAM_ERROR;
        }
        state = new InflateState();
        strm.state = state;
        state.window = null;
        ret = inflateReset2(strm, windowBits);
        if (ret !== Z_OK) {
          strm.state = null;
        }
        return ret;
      }
      function inflateInit(strm) {
        return inflateInit2(strm, DEF_WBITS);
      }
      var virgin = true;
      var lenfix;
      var distfix;
      function fixedtables(state) {
        if (virgin) {
          var sym;
          lenfix = new utils.Buf32(512);
          distfix = new utils.Buf32(32);
          sym = 0;
          while (sym < 144) {
            state.lens[sym++] = 8;
          }
          while (sym < 256) {
            state.lens[sym++] = 9;
          }
          while (sym < 280) {
            state.lens[sym++] = 7;
          }
          while (sym < 288) {
            state.lens[sym++] = 8;
          }
          inflate_table(LENS, state.lens, 0, 288, lenfix, 0, state.work, { bits: 9 });
          sym = 0;
          while (sym < 32) {
            state.lens[sym++] = 5;
          }
          inflate_table(DISTS, state.lens, 0, 32, distfix, 0, state.work, { bits: 5 });
          virgin = false;
        }
        state.lencode = lenfix;
        state.lenbits = 9;
        state.distcode = distfix;
        state.distbits = 5;
      }
      function updatewindow(strm, src, end, copy) {
        var dist;
        var state = strm.state;
        if (state.window === null) {
          state.wsize = 1 << state.wbits;
          state.wnext = 0;
          state.whave = 0;
          state.window = new utils.Buf8(state.wsize);
        }
        if (copy >= state.wsize) {
          utils.arraySet(state.window, src, end - state.wsize, state.wsize, 0);
          state.wnext = 0;
          state.whave = state.wsize;
        } else {
          dist = state.wsize - state.wnext;
          if (dist > copy) {
            dist = copy;
          }
          utils.arraySet(state.window, src, end - copy, dist, state.wnext);
          copy -= dist;
          if (copy) {
            utils.arraySet(state.window, src, end - copy, copy, 0);
            state.wnext = copy;
            state.whave = state.wsize;
          } else {
            state.wnext += dist;
            if (state.wnext === state.wsize) {
              state.wnext = 0;
            }
            if (state.whave < state.wsize) {
              state.whave += dist;
            }
          }
        }
        return 0;
      }
      function inflate(strm, flush) {
        var state;
        var input, output;
        var next;
        var put;
        var have, left;
        var hold;
        var bits;
        var _in, _out;
        var copy;
        var from;
        var from_source;
        var here = 0;
        var here_bits, here_op, here_val;
        var last_bits, last_op, last_val;
        var len;
        var ret;
        var hbuf = new utils.Buf8(4);
        var opts;
        var n;
        var order = (
          /* permutation of code lengths */
          [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15]
        );
        if (!strm || !strm.state || !strm.output || !strm.input && strm.avail_in !== 0) {
          return Z_STREAM_ERROR;
        }
        state = strm.state;
        if (state.mode === TYPE) {
          state.mode = TYPEDO;
        }
        put = strm.next_out;
        output = strm.output;
        left = strm.avail_out;
        next = strm.next_in;
        input = strm.input;
        have = strm.avail_in;
        hold = state.hold;
        bits = state.bits;
        _in = have;
        _out = left;
        ret = Z_OK;
        inf_leave:
          for (; ; ) {
            switch (state.mode) {
              case HEAD2:
                if (state.wrap === 0) {
                  state.mode = TYPEDO;
                  break;
                }
                while (bits < 16) {
                  if (have === 0) {
                    break inf_leave;
                  }
                  have--;
                  hold += input[next++] << bits;
                  bits += 8;
                }
                if (state.wrap & 2 && hold === 35615) {
                  state.check = 0;
                  hbuf[0] = hold & 255;
                  hbuf[1] = hold >>> 8 & 255;
                  state.check = crc323(state.check, hbuf, 2, 0);
                  hold = 0;
                  bits = 0;
                  state.mode = FLAGS;
                  break;
                }
                state.flags = 0;
                if (state.head) {
                  state.head.done = false;
                }
                if (!(state.wrap & 1) || /* check if zlib header allowed */
                (((hold & 255) << 8) + (hold >> 8)) % 31) {
                  strm.msg = "incorrect header check";
                  state.mode = BAD;
                  break;
                }
                if ((hold & 15) !== Z_DEFLATED) {
                  strm.msg = "unknown compression method";
                  state.mode = BAD;
                  break;
                }
                hold >>>= 4;
                bits -= 4;
                len = (hold & 15) + 8;
                if (state.wbits === 0) {
                  state.wbits = len;
                } else if (len > state.wbits) {
                  strm.msg = "invalid window size";
                  state.mode = BAD;
                  break;
                }
                state.dmax = 1 << len;
                strm.adler = state.check = 1;
                state.mode = hold & 512 ? DICTID : TYPE;
                hold = 0;
                bits = 0;
                break;
              case FLAGS:
                while (bits < 16) {
                  if (have === 0) {
                    break inf_leave;
                  }
                  have--;
                  hold += input[next++] << bits;
                  bits += 8;
                }
                state.flags = hold;
                if ((state.flags & 255) !== Z_DEFLATED) {
                  strm.msg = "unknown compression method";
                  state.mode = BAD;
                  break;
                }
                if (state.flags & 57344) {
                  strm.msg = "unknown header flags set";
                  state.mode = BAD;
                  break;
                }
                if (state.head) {
                  state.head.text = hold >> 8 & 1;
                }
                if (state.flags & 512) {
                  hbuf[0] = hold & 255;
                  hbuf[1] = hold >>> 8 & 255;
                  state.check = crc323(state.check, hbuf, 2, 0);
                }
                hold = 0;
                bits = 0;
                state.mode = TIME;
              /* falls through */
              case TIME:
                while (bits < 32) {
                  if (have === 0) {
                    break inf_leave;
                  }
                  have--;
                  hold += input[next++] << bits;
                  bits += 8;
                }
                if (state.head) {
                  state.head.time = hold;
                }
                if (state.flags & 512) {
                  hbuf[0] = hold & 255;
                  hbuf[1] = hold >>> 8 & 255;
                  hbuf[2] = hold >>> 16 & 255;
                  hbuf[3] = hold >>> 24 & 255;
                  state.check = crc323(state.check, hbuf, 4, 0);
                }
                hold = 0;
                bits = 0;
                state.mode = OS;
              /* falls through */
              case OS:
                while (bits < 16) {
                  if (have === 0) {
                    break inf_leave;
                  }
                  have--;
                  hold += input[next++] << bits;
                  bits += 8;
                }
                if (state.head) {
                  state.head.xflags = hold & 255;
                  state.head.os = hold >> 8;
                }
                if (state.flags & 512) {
                  hbuf[0] = hold & 255;
                  hbuf[1] = hold >>> 8 & 255;
                  state.check = crc323(state.check, hbuf, 2, 0);
                }
                hold = 0;
                bits = 0;
                state.mode = EXLEN;
              /* falls through */
              case EXLEN:
                if (state.flags & 1024) {
                  while (bits < 16) {
                    if (have === 0) {
                      break inf_leave;
                    }
                    have--;
                    hold += input[next++] << bits;
                    bits += 8;
                  }
                  state.length = hold;
                  if (state.head) {
                    state.head.extra_len = hold;
                  }
                  if (state.flags & 512) {
                    hbuf[0] = hold & 255;
                    hbuf[1] = hold >>> 8 & 255;
                    state.check = crc323(state.check, hbuf, 2, 0);
                  }
                  hold = 0;
                  bits = 0;
                } else if (state.head) {
                  state.head.extra = null;
                }
                state.mode = EXTRA;
              /* falls through */
              case EXTRA:
                if (state.flags & 1024) {
                  copy = state.length;
                  if (copy > have) {
                    copy = have;
                  }
                  if (copy) {
                    if (state.head) {
                      len = state.head.extra_len - state.length;
                      if (!state.head.extra) {
                        state.head.extra = new Array(state.head.extra_len);
                      }
                      utils.arraySet(
                        state.head.extra,
                        input,
                        next,
                        // extra field is limited to 65536 bytes
                        // - no need for additional size check
                        copy,
                        /*len + copy > state.head.extra_max - len ? state.head.extra_max : copy,*/
                        len
                      );
                    }
                    if (state.flags & 512) {
                      state.check = crc323(state.check, input, copy, next);
                    }
                    have -= copy;
                    next += copy;
                    state.length -= copy;
                  }
                  if (state.length) {
                    break inf_leave;
                  }
                }
                state.length = 0;
                state.mode = NAME;
              /* falls through */
              case NAME:
                if (state.flags & 2048) {
                  if (have === 0) {
                    break inf_leave;
                  }
                  copy = 0;
                  do {
                    len = input[next + copy++];
                    if (state.head && len && state.length < 65536) {
                      state.head.name += String.fromCharCode(len);
                    }
                  } while (len && copy < have);
                  if (state.flags & 512) {
                    state.check = crc323(state.check, input, copy, next);
                  }
                  have -= copy;
                  next += copy;
                  if (len) {
                    break inf_leave;
                  }
                } else if (state.head) {
                  state.head.name = null;
                }
                state.length = 0;
                state.mode = COMMENT;
              /* falls through */
              case COMMENT:
                if (state.flags & 4096) {
                  if (have === 0) {
                    break inf_leave;
                  }
                  copy = 0;
                  do {
                    len = input[next + copy++];
                    if (state.head && len && state.length < 65536) {
                      state.head.comment += String.fromCharCode(len);
                    }
                  } while (len && copy < have);
                  if (state.flags & 512) {
                    state.check = crc323(state.check, input, copy, next);
                  }
                  have -= copy;
                  next += copy;
                  if (len) {
                    break inf_leave;
                  }
                } else if (state.head) {
                  state.head.comment = null;
                }
                state.mode = HCRC;
              /* falls through */
              case HCRC:
                if (state.flags & 512) {
                  while (bits < 16) {
                    if (have === 0) {
                      break inf_leave;
                    }
                    have--;
                    hold += input[next++] << bits;
                    bits += 8;
                  }
                  if (hold !== (state.check & 65535)) {
                    strm.msg = "header crc mismatch";
                    state.mode = BAD;
                    break;
                  }
                  hold = 0;
                  bits = 0;
                }
                if (state.head) {
                  state.head.hcrc = state.flags >> 9 & 1;
                  state.head.done = true;
                }
                strm.adler = state.check = 0;
                state.mode = TYPE;
                break;
              case DICTID:
                while (bits < 32) {
                  if (have === 0) {
                    break inf_leave;
                  }
                  have--;
                  hold += input[next++] << bits;
                  bits += 8;
                }
                strm.adler = state.check = zswap32(hold);
                hold = 0;
                bits = 0;
                state.mode = DICT;
              /* falls through */
              case DICT:
                if (state.havedict === 0) {
                  strm.next_out = put;
                  strm.avail_out = left;
                  strm.next_in = next;
                  strm.avail_in = have;
                  state.hold = hold;
                  state.bits = bits;
                  return Z_NEED_DICT;
                }
                strm.adler = state.check = 1;
                state.mode = TYPE;
              /* falls through */
              case TYPE:
                if (flush === Z_BLOCK || flush === Z_TREES) {
                  break inf_leave;
                }
              /* falls through */
              case TYPEDO:
                if (state.last) {
                  hold >>>= bits & 7;
                  bits -= bits & 7;
                  state.mode = CHECK;
                  break;
                }
                while (bits < 3) {
                  if (have === 0) {
                    break inf_leave;
                  }
                  have--;
                  hold += input[next++] << bits;
                  bits += 8;
                }
                state.last = hold & 1;
                hold >>>= 1;
                bits -= 1;
                switch (hold & 3) {
                  case 0:
                    state.mode = STORED;
                    break;
                  case 1:
                    fixedtables(state);
                    state.mode = LEN_;
                    if (flush === Z_TREES) {
                      hold >>>= 2;
                      bits -= 2;
                      break inf_leave;
                    }
                    break;
                  case 2:
                    state.mode = TABLE;
                    break;
                  case 3:
                    strm.msg = "invalid block type";
                    state.mode = BAD;
                }
                hold >>>= 2;
                bits -= 2;
                break;
              case STORED:
                hold >>>= bits & 7;
                bits -= bits & 7;
                while (bits < 32) {
                  if (have === 0) {
                    break inf_leave;
                  }
                  have--;
                  hold += input[next++] << bits;
                  bits += 8;
                }
                if ((hold & 65535) !== (hold >>> 16 ^ 65535)) {
                  strm.msg = "invalid stored block lengths";
                  state.mode = BAD;
                  break;
                }
                state.length = hold & 65535;
                hold = 0;
                bits = 0;
                state.mode = COPY_;
                if (flush === Z_TREES) {
                  break inf_leave;
                }
              /* falls through */
              case COPY_:
                state.mode = COPY;
              /* falls through */
              case COPY:
                copy = state.length;
                if (copy) {
                  if (copy > have) {
                    copy = have;
                  }
                  if (copy > left) {
                    copy = left;
                  }
                  if (copy === 0) {
                    break inf_leave;
                  }
                  utils.arraySet(output, input, next, copy, put);
                  have -= copy;
                  next += copy;
                  left -= copy;
                  put += copy;
                  state.length -= copy;
                  break;
                }
                state.mode = TYPE;
                break;
              case TABLE:
                while (bits < 14) {
                  if (have === 0) {
                    break inf_leave;
                  }
                  have--;
                  hold += input[next++] << bits;
                  bits += 8;
                }
                state.nlen = (hold & 31) + 257;
                hold >>>= 5;
                bits -= 5;
                state.ndist = (hold & 31) + 1;
                hold >>>= 5;
                bits -= 5;
                state.ncode = (hold & 15) + 4;
                hold >>>= 4;
                bits -= 4;
                if (state.nlen > 286 || state.ndist > 30) {
                  strm.msg = "too many length or distance symbols";
                  state.mode = BAD;
                  break;
                }
                state.have = 0;
                state.mode = LENLENS;
              /* falls through */
              case LENLENS:
                while (state.have < state.ncode) {
                  while (bits < 3) {
                    if (have === 0) {
                      break inf_leave;
                    }
                    have--;
                    hold += input[next++] << bits;
                    bits += 8;
                  }
                  state.lens[order[state.have++]] = hold & 7;
                  hold >>>= 3;
                  bits -= 3;
                }
                while (state.have < 19) {
                  state.lens[order[state.have++]] = 0;
                }
                state.lencode = state.lendyn;
                state.lenbits = 7;
                opts = { bits: state.lenbits };
                ret = inflate_table(CODES2, state.lens, 0, 19, state.lencode, 0, state.work, opts);
                state.lenbits = opts.bits;
                if (ret) {
                  strm.msg = "invalid code lengths set";
                  state.mode = BAD;
                  break;
                }
                state.have = 0;
                state.mode = CODELENS;
              /* falls through */
              case CODELENS:
                while (state.have < state.nlen + state.ndist) {
                  for (; ; ) {
                    here = state.lencode[hold & (1 << state.lenbits) - 1];
                    here_bits = here >>> 24;
                    here_op = here >>> 16 & 255;
                    here_val = here & 65535;
                    if (here_bits <= bits) {
                      break;
                    }
                    if (have === 0) {
                      break inf_leave;
                    }
                    have--;
                    hold += input[next++] << bits;
                    bits += 8;
                  }
                  if (here_val < 16) {
                    hold >>>= here_bits;
                    bits -= here_bits;
                    state.lens[state.have++] = here_val;
                  } else {
                    if (here_val === 16) {
                      n = here_bits + 2;
                      while (bits < n) {
                        if (have === 0) {
                          break inf_leave;
                        }
                        have--;
                        hold += input[next++] << bits;
                        bits += 8;
                      }
                      hold >>>= here_bits;
                      bits -= here_bits;
                      if (state.have === 0) {
                        strm.msg = "invalid bit length repeat";
                        state.mode = BAD;
                        break;
                      }
                      len = state.lens[state.have - 1];
                      copy = 3 + (hold & 3);
                      hold >>>= 2;
                      bits -= 2;
                    } else if (here_val === 17) {
                      n = here_bits + 3;
                      while (bits < n) {
                        if (have === 0) {
                          break inf_leave;
                        }
                        have--;
                        hold += input[next++] << bits;
                        bits += 8;
                      }
                      hold >>>= here_bits;
                      bits -= here_bits;
                      len = 0;
                      copy = 3 + (hold & 7);
                      hold >>>= 3;
                      bits -= 3;
                    } else {
                      n = here_bits + 7;
                      while (bits < n) {
                        if (have === 0) {
                          break inf_leave;
                        }
                        have--;
                        hold += input[next++] << bits;
                        bits += 8;
                      }
                      hold >>>= here_bits;
                      bits -= here_bits;
                      len = 0;
                      copy = 11 + (hold & 127);
                      hold >>>= 7;
                      bits -= 7;
                    }
                    if (state.have + copy > state.nlen + state.ndist) {
                      strm.msg = "invalid bit length repeat";
                      state.mode = BAD;
                      break;
                    }
                    while (copy--) {
                      state.lens[state.have++] = len;
                    }
                  }
                }
                if (state.mode === BAD) {
                  break;
                }
                if (state.lens[256] === 0) {
                  strm.msg = "invalid code -- missing end-of-block";
                  state.mode = BAD;
                  break;
                }
                state.lenbits = 9;
                opts = { bits: state.lenbits };
                ret = inflate_table(LENS, state.lens, 0, state.nlen, state.lencode, 0, state.work, opts);
                state.lenbits = opts.bits;
                if (ret) {
                  strm.msg = "invalid literal/lengths set";
                  state.mode = BAD;
                  break;
                }
                state.distbits = 6;
                state.distcode = state.distdyn;
                opts = { bits: state.distbits };
                ret = inflate_table(DISTS, state.lens, state.nlen, state.ndist, state.distcode, 0, state.work, opts);
                state.distbits = opts.bits;
                if (ret) {
                  strm.msg = "invalid distances set";
                  state.mode = BAD;
                  break;
                }
                state.mode = LEN_;
                if (flush === Z_TREES) {
                  break inf_leave;
                }
              /* falls through */
              case LEN_:
                state.mode = LEN;
              /* falls through */
              case LEN:
                if (have >= 6 && left >= 258) {
                  strm.next_out = put;
                  strm.avail_out = left;
                  strm.next_in = next;
                  strm.avail_in = have;
                  state.hold = hold;
                  state.bits = bits;
                  inflate_fast(strm, _out);
                  put = strm.next_out;
                  output = strm.output;
                  left = strm.avail_out;
                  next = strm.next_in;
                  input = strm.input;
                  have = strm.avail_in;
                  hold = state.hold;
                  bits = state.bits;
                  if (state.mode === TYPE) {
                    state.back = -1;
                  }
                  break;
                }
                state.back = 0;
                for (; ; ) {
                  here = state.lencode[hold & (1 << state.lenbits) - 1];
                  here_bits = here >>> 24;
                  here_op = here >>> 16 & 255;
                  here_val = here & 65535;
                  if (here_bits <= bits) {
                    break;
                  }
                  if (have === 0) {
                    break inf_leave;
                  }
                  have--;
                  hold += input[next++] << bits;
                  bits += 8;
                }
                if (here_op && (here_op & 240) === 0) {
                  last_bits = here_bits;
                  last_op = here_op;
                  last_val = here_val;
                  for (; ; ) {
                    here = state.lencode[last_val + ((hold & (1 << last_bits + last_op) - 1) >> last_bits)];
                    here_bits = here >>> 24;
                    here_op = here >>> 16 & 255;
                    here_val = here & 65535;
                    if (last_bits + here_bits <= bits) {
                      break;
                    }
                    if (have === 0) {
                      break inf_leave;
                    }
                    have--;
                    hold += input[next++] << bits;
                    bits += 8;
                  }
                  hold >>>= last_bits;
                  bits -= last_bits;
                  state.back += last_bits;
                }
                hold >>>= here_bits;
                bits -= here_bits;
                state.back += here_bits;
                state.length = here_val;
                if (here_op === 0) {
                  state.mode = LIT;
                  break;
                }
                if (here_op & 32) {
                  state.back = -1;
                  state.mode = TYPE;
                  break;
                }
                if (here_op & 64) {
                  strm.msg = "invalid literal/length code";
                  state.mode = BAD;
                  break;
                }
                state.extra = here_op & 15;
                state.mode = LENEXT;
              /* falls through */
              case LENEXT:
                if (state.extra) {
                  n = state.extra;
                  while (bits < n) {
                    if (have === 0) {
                      break inf_leave;
                    }
                    have--;
                    hold += input[next++] << bits;
                    bits += 8;
                  }
                  state.length += hold & (1 << state.extra) - 1;
                  hold >>>= state.extra;
                  bits -= state.extra;
                  state.back += state.extra;
                }
                state.was = state.length;
                state.mode = DIST;
              /* falls through */
              case DIST:
                for (; ; ) {
                  here = state.distcode[hold & (1 << state.distbits) - 1];
                  here_bits = here >>> 24;
                  here_op = here >>> 16 & 255;
                  here_val = here & 65535;
                  if (here_bits <= bits) {
                    break;
                  }
                  if (have === 0) {
                    break inf_leave;
                  }
                  have--;
                  hold += input[next++] << bits;
                  bits += 8;
                }
                if ((here_op & 240) === 0) {
                  last_bits = here_bits;
                  last_op = here_op;
                  last_val = here_val;
                  for (; ; ) {
                    here = state.distcode[last_val + ((hold & (1 << last_bits + last_op) - 1) >> last_bits)];
                    here_bits = here >>> 24;
                    here_op = here >>> 16 & 255;
                    here_val = here & 65535;
                    if (last_bits + here_bits <= bits) {
                      break;
                    }
                    if (have === 0) {
                      break inf_leave;
                    }
                    have--;
                    hold += input[next++] << bits;
                    bits += 8;
                  }
                  hold >>>= last_bits;
                  bits -= last_bits;
                  state.back += last_bits;
                }
                hold >>>= here_bits;
                bits -= here_bits;
                state.back += here_bits;
                if (here_op & 64) {
                  strm.msg = "invalid distance code";
                  state.mode = BAD;
                  break;
                }
                state.offset = here_val;
                state.extra = here_op & 15;
                state.mode = DISTEXT;
              /* falls through */
              case DISTEXT:
                if (state.extra) {
                  n = state.extra;
                  while (bits < n) {
                    if (have === 0) {
                      break inf_leave;
                    }
                    have--;
                    hold += input[next++] << bits;
                    bits += 8;
                  }
                  state.offset += hold & (1 << state.extra) - 1;
                  hold >>>= state.extra;
                  bits -= state.extra;
                  state.back += state.extra;
                }
                if (state.offset > state.dmax) {
                  strm.msg = "invalid distance too far back";
                  state.mode = BAD;
                  break;
                }
                state.mode = MATCH;
              /* falls through */
              case MATCH:
                if (left === 0) {
                  break inf_leave;
                }
                copy = _out - left;
                if (state.offset > copy) {
                  copy = state.offset - copy;
                  if (copy > state.whave) {
                    if (state.sane) {
                      strm.msg = "invalid distance too far back";
                      state.mode = BAD;
                      break;
                    }
                  }
                  if (copy > state.wnext) {
                    copy -= state.wnext;
                    from = state.wsize - copy;
                  } else {
                    from = state.wnext - copy;
                  }
                  if (copy > state.length) {
                    copy = state.length;
                  }
                  from_source = state.window;
                } else {
                  from_source = output;
                  from = put - state.offset;
                  copy = state.length;
                }
                if (copy > left) {
                  copy = left;
                }
                left -= copy;
                state.length -= copy;
                do {
                  output[put++] = from_source[from++];
                } while (--copy);
                if (state.length === 0) {
                  state.mode = LEN;
                }
                break;
              case LIT:
                if (left === 0) {
                  break inf_leave;
                }
                output[put++] = state.length;
                left--;
                state.mode = LEN;
                break;
              case CHECK:
                if (state.wrap) {
                  while (bits < 32) {
                    if (have === 0) {
                      break inf_leave;
                    }
                    have--;
                    hold |= input[next++] << bits;
                    bits += 8;
                  }
                  _out -= left;
                  strm.total_out += _out;
                  state.total += _out;
                  if (_out) {
                    strm.adler = state.check = /*UPDATE(state.check, put - _out, _out);*/
                    state.flags ? crc323(state.check, output, _out, put - _out) : adler32(state.check, output, _out, put - _out);
                  }
                  _out = left;
                  if ((state.flags ? hold : zswap32(hold)) !== state.check) {
                    strm.msg = "incorrect data check";
                    state.mode = BAD;
                    break;
                  }
                  hold = 0;
                  bits = 0;
                }
                state.mode = LENGTH;
              /* falls through */
              case LENGTH:
                if (state.wrap && state.flags) {
                  while (bits < 32) {
                    if (have === 0) {
                      break inf_leave;
                    }
                    have--;
                    hold += input[next++] << bits;
                    bits += 8;
                  }
                  if (hold !== (state.total & 4294967295)) {
                    strm.msg = "incorrect length check";
                    state.mode = BAD;
                    break;
                  }
                  hold = 0;
                  bits = 0;
                }
                state.mode = DONE;
              /* falls through */
              case DONE:
                ret = Z_STREAM_END;
                break inf_leave;
              case BAD:
                ret = Z_DATA_ERROR;
                break inf_leave;
              case MEM:
                return Z_MEM_ERROR;
              case SYNC:
              /* falls through */
              default:
                return Z_STREAM_ERROR;
            }
          }
        strm.next_out = put;
        strm.avail_out = left;
        strm.next_in = next;
        strm.avail_in = have;
        state.hold = hold;
        state.bits = bits;
        if (state.wsize || _out !== strm.avail_out && state.mode < BAD && (state.mode < CHECK || flush !== Z_FINISH)) {
          if (updatewindow(strm, strm.output, strm.next_out, _out - strm.avail_out)) {
            state.mode = MEM;
            return Z_MEM_ERROR;
          }
        }
        _in -= strm.avail_in;
        _out -= strm.avail_out;
        strm.total_in += _in;
        strm.total_out += _out;
        state.total += _out;
        if (state.wrap && _out) {
          strm.adler = state.check = /*UPDATE(state.check, strm.next_out - _out, _out);*/
          state.flags ? crc323(state.check, output, _out, strm.next_out - _out) : adler32(state.check, output, _out, strm.next_out - _out);
        }
        strm.data_type = state.bits + (state.last ? 64 : 0) + (state.mode === TYPE ? 128 : 0) + (state.mode === LEN_ || state.mode === COPY_ ? 256 : 0);
        if ((_in === 0 && _out === 0 || flush === Z_FINISH) && ret === Z_OK) {
          ret = Z_BUF_ERROR;
        }
        return ret;
      }
      function inflateEnd(strm) {
        if (!strm || !strm.state) {
          return Z_STREAM_ERROR;
        }
        var state = strm.state;
        if (state.window) {
          state.window = null;
        }
        strm.state = null;
        return Z_OK;
      }
      function inflateGetHeader(strm, head) {
        var state;
        if (!strm || !strm.state) {
          return Z_STREAM_ERROR;
        }
        state = strm.state;
        if ((state.wrap & 2) === 0) {
          return Z_STREAM_ERROR;
        }
        state.head = head;
        head.done = false;
        return Z_OK;
      }
      function inflateSetDictionary(strm, dictionary) {
        var dictLength = dictionary.length;
        var state;
        var dictid;
        var ret;
        if (!strm || !strm.state) {
          return Z_STREAM_ERROR;
        }
        state = strm.state;
        if (state.wrap !== 0 && state.mode !== DICT) {
          return Z_STREAM_ERROR;
        }
        if (state.mode === DICT) {
          dictid = 1;
          dictid = adler32(dictid, dictionary, dictLength, 0);
          if (dictid !== state.check) {
            return Z_DATA_ERROR;
          }
        }
        ret = updatewindow(strm, dictionary, dictLength, dictLength);
        if (ret) {
          state.mode = MEM;
          return Z_MEM_ERROR;
        }
        state.havedict = 1;
        return Z_OK;
      }
      exports.inflateReset = inflateReset;
      exports.inflateReset2 = inflateReset2;
      exports.inflateResetKeep = inflateResetKeep;
      exports.inflateInit = inflateInit;
      exports.inflateInit2 = inflateInit2;
      exports.inflate = inflate;
      exports.inflateEnd = inflateEnd;
      exports.inflateGetHeader = inflateGetHeader;
      exports.inflateSetDictionary = inflateSetDictionary;
      exports.inflateInfo = "pako inflate (from Nodeca project)";
    }
  });

  // ../../../../../opt/npm-tools/node_modules/pako/lib/zlib/constants.js
  var require_constants = __commonJS({
    "../../../../../opt/npm-tools/node_modules/pako/lib/zlib/constants.js"(exports, module) {
      "use strict";
      module.exports = {
        /* Allowed flush values; see deflate() and inflate() below for details */
        Z_NO_FLUSH: 0,
        Z_PARTIAL_FLUSH: 1,
        Z_SYNC_FLUSH: 2,
        Z_FULL_FLUSH: 3,
        Z_FINISH: 4,
        Z_BLOCK: 5,
        Z_TREES: 6,
        /* Return codes for the compression/decompression functions. Negative values
        * are errors, positive values are used for special but normal events.
        */
        Z_OK: 0,
        Z_STREAM_END: 1,
        Z_NEED_DICT: 2,
        Z_ERRNO: -1,
        Z_STREAM_ERROR: -2,
        Z_DATA_ERROR: -3,
        //Z_MEM_ERROR:     -4,
        Z_BUF_ERROR: -5,
        //Z_VERSION_ERROR: -6,
        /* compression levels */
        Z_NO_COMPRESSION: 0,
        Z_BEST_SPEED: 1,
        Z_BEST_COMPRESSION: 9,
        Z_DEFAULT_COMPRESSION: -1,
        Z_FILTERED: 1,
        Z_HUFFMAN_ONLY: 2,
        Z_RLE: 3,
        Z_FIXED: 4,
        Z_DEFAULT_STRATEGY: 0,
        /* Possible values of the data_type field (though see inflate()) */
        Z_BINARY: 0,
        Z_TEXT: 1,
        //Z_ASCII:                1, // = Z_TEXT (deprecated)
        Z_UNKNOWN: 2,
        /* The deflate compression method */
        Z_DEFLATED: 8
        //Z_NULL:                 null // Use -1 or null inline, depending on var type
      };
    }
  });

  // ../../../../../opt/npm-tools/node_modules/pako/lib/zlib/gzheader.js
  var require_gzheader = __commonJS({
    "../../../../../opt/npm-tools/node_modules/pako/lib/zlib/gzheader.js"(exports, module) {
      "use strict";
      function GZheader() {
        this.text = 0;
        this.time = 0;
        this.xflags = 0;
        this.os = 0;
        this.extra = null;
        this.extra_len = 0;
        this.name = "";
        this.comment = "";
        this.hcrc = 0;
        this.done = false;
      }
      module.exports = GZheader;
    }
  });

  // ../../../../../opt/npm-tools/node_modules/pako/lib/inflate.js
  var require_inflate2 = __commonJS({
    "../../../../../opt/npm-tools/node_modules/pako/lib/inflate.js"(exports) {
      "use strict";
      var zlib_inflate = require_inflate();
      var utils = require_common();
      var strings = require_strings();
      var c = require_constants();
      var msg = require_messages();
      var ZStream = require_zstream();
      var GZheader = require_gzheader();
      var toString = Object.prototype.toString;
      function Inflate(options) {
        if (!(this instanceof Inflate)) return new Inflate(options);
        this.options = utils.assign({
          chunkSize: 16384,
          windowBits: 0,
          to: ""
        }, options || {});
        var opt = this.options;
        if (opt.raw && opt.windowBits >= 0 && opt.windowBits < 16) {
          opt.windowBits = -opt.windowBits;
          if (opt.windowBits === 0) {
            opt.windowBits = -15;
          }
        }
        if (opt.windowBits >= 0 && opt.windowBits < 16 && !(options && options.windowBits)) {
          opt.windowBits += 32;
        }
        if (opt.windowBits > 15 && opt.windowBits < 48) {
          if ((opt.windowBits & 15) === 0) {
            opt.windowBits |= 15;
          }
        }
        this.err = 0;
        this.msg = "";
        this.ended = false;
        this.chunks = [];
        this.strm = new ZStream();
        this.strm.avail_out = 0;
        var status = zlib_inflate.inflateInit2(
          this.strm,
          opt.windowBits
        );
        if (status !== c.Z_OK) {
          throw new Error(msg[status]);
        }
        this.header = new GZheader();
        zlib_inflate.inflateGetHeader(this.strm, this.header);
        if (opt.dictionary) {
          if (typeof opt.dictionary === "string") {
            opt.dictionary = strings.string2buf(opt.dictionary);
          } else if (toString.call(opt.dictionary) === "[object ArrayBuffer]") {
            opt.dictionary = new Uint8Array(opt.dictionary);
          }
          if (opt.raw) {
            status = zlib_inflate.inflateSetDictionary(this.strm, opt.dictionary);
            if (status !== c.Z_OK) {
              throw new Error(msg[status]);
            }
          }
        }
      }
      Inflate.prototype.push = function(data, mode) {
        var strm = this.strm;
        var chunkSize = this.options.chunkSize;
        var dictionary = this.options.dictionary;
        var status, _mode;
        var next_out_utf8, tail, utf8str;
        var allowBufError = false;
        if (this.ended) {
          return false;
        }
        _mode = mode === ~~mode ? mode : mode === true ? c.Z_FINISH : c.Z_NO_FLUSH;
        if (typeof data === "string") {
          strm.input = strings.binstring2buf(data);
        } else if (toString.call(data) === "[object ArrayBuffer]") {
          strm.input = new Uint8Array(data);
        } else {
          strm.input = data;
        }
        strm.next_in = 0;
        strm.avail_in = strm.input.length;
        do {
          if (strm.avail_out === 0) {
            strm.output = new utils.Buf8(chunkSize);
            strm.next_out = 0;
            strm.avail_out = chunkSize;
          }
          status = zlib_inflate.inflate(strm, c.Z_NO_FLUSH);
          if (status === c.Z_NEED_DICT && dictionary) {
            status = zlib_inflate.inflateSetDictionary(this.strm, dictionary);
          }
          if (status === c.Z_BUF_ERROR && allowBufError === true) {
            status = c.Z_OK;
            allowBufError = false;
          }
          if (status !== c.Z_STREAM_END && status !== c.Z_OK) {
            this.onEnd(status);
            this.ended = true;
            return false;
          }
          if (strm.next_out) {
            if (strm.avail_out === 0 || status === c.Z_STREAM_END || strm.avail_in === 0 && (_mode === c.Z_FINISH || _mode === c.Z_SYNC_FLUSH)) {
              if (this.options.to === "string") {
                next_out_utf8 = strings.utf8border(strm.output, strm.next_out);
                tail = strm.next_out - next_out_utf8;
                utf8str = strings.buf2string(strm.output, next_out_utf8);
                strm.next_out = tail;
                strm.avail_out = chunkSize - tail;
                if (tail) {
                  utils.arraySet(strm.output, strm.output, next_out_utf8, tail, 0);
                }
                this.onData(utf8str);
              } else {
                this.onData(utils.shrinkBuf(strm.output, strm.next_out));
              }
            }
          }
          if (strm.avail_in === 0 && strm.avail_out === 0) {
            allowBufError = true;
          }
        } while ((strm.avail_in > 0 || strm.avail_out === 0) && status !== c.Z_STREAM_END);
        if (status === c.Z_STREAM_END) {
          _mode = c.Z_FINISH;
        }
        if (_mode === c.Z_FINISH) {
          status = zlib_inflate.inflateEnd(this.strm);
          this.onEnd(status);
          this.ended = true;
          return status === c.Z_OK;
        }
        if (_mode === c.Z_SYNC_FLUSH) {
          this.onEnd(c.Z_OK);
          strm.avail_out = 0;
          return true;
        }
        return true;
      };
      Inflate.prototype.onData = function(chunk) {
        this.chunks.push(chunk);
      };
      Inflate.prototype.onEnd = function(status) {
        if (status === c.Z_OK) {
          if (this.options.to === "string") {
            this.result = this.chunks.join("");
          } else {
            this.result = utils.flattenChunks(this.chunks);
          }
        }
        this.chunks = [];
        this.err = status;
        this.msg = this.strm.msg;
      };
      function inflate(input, options) {
        var inflator = new Inflate(options);
        inflator.push(input, true);
        if (inflator.err) {
          throw inflator.msg || msg[inflator.err];
        }
        return inflator.result;
      }
      function inflateRaw(input, options) {
        options = options || {};
        options.raw = true;
        return inflate(input, options);
      }
      exports.Inflate = Inflate;
      exports.inflate = inflate;
      exports.inflateRaw = inflateRaw;
      exports.ungzip = inflate;
    }
  });

  // ../../../../../opt/npm-tools/node_modules/pako/index.js
  var require_pako = __commonJS({
    "../../../../../opt/npm-tools/node_modules/pako/index.js"(exports, module) {
      "use strict";
      var assign = require_common().assign;
      var deflate = require_deflate2();
      var inflate = require_inflate2();
      var constants = require_constants();
      var pako7 = {};
      assign(pako7, deflate, inflate, constants);
      module.exports = pako7;
    }
  });

  // src/bd.js
  var bd_exports = {};
  __export(bd_exports, {
    default: () => Tropfen
  });

  // virt:tropfen:worker-src
  var tropfen_worker_src_default = '(()=>{var df=Object.create;var co=Object.defineProperty;var pf=Object.getOwnPropertyDescriptor;var gf=Object.getOwnPropertyNames;var _f=Object.getPrototypeOf,mf=Object.prototype.hasOwnProperty;var ot=(t,e)=>()=>{try{return e||t((e={exports:{}}).exports,e),e.exports}catch(n){throw e=0,n}};var bf=(t,e,n,r)=>{if(e&&typeof e=="object"||typeof e=="function")for(let i of gf(e))!mf.call(t,i)&&i!==n&&co(t,i,{get:()=>e[i],enumerable:!(r=pf(e,i))||r.enumerable});return t};var mn=(t,e,n)=>(n=t!=null?df(_f(t)):{},bf(e||!t||!t.__esModule?co(n,"default",{value:t,enumerable:!0}):n,t));var Jt=ot(ft=>{"use strict";var cu=typeof Uint8Array<"u"&&typeof Uint16Array<"u"&&typeof Int32Array<"u";function fu(t,e){return Object.prototype.hasOwnProperty.call(t,e)}ft.assign=function(t){for(var e=Array.prototype.slice.call(arguments,1);e.length;){var n=e.shift();if(n){if(typeof n!="object")throw new TypeError(n+"must be non-object");for(var r in n)fu(n,r)&&(t[r]=n[r])}}return t};ft.shrinkBuf=function(t,e){return t.length===e?t:t.subarray?t.subarray(0,e):(t.length=e,t)};var uu={arraySet:function(t,e,n,r,i){if(e.subarray&&t.subarray){t.set(e.subarray(n,n+r),i);return}for(var s=0;s<r;s++)t[i+s]=e[n+s]},flattenChunks:function(t){var e,n,r,i,s,a;for(r=0,e=0,n=t.length;e<n;e++)r+=t[e].length;for(a=new Uint8Array(r),i=0,e=0,n=t.length;e<n;e++)s=t[e],a.set(s,i),i+=s.length;return a}},du={arraySet:function(t,e,n,r,i){for(var s=0;s<r;s++)t[i+s]=e[n+s]},flattenChunks:function(t){return[].concat.apply([],t)}};ft.setTyped=function(t){t?(ft.Buf8=Uint8Array,ft.Buf16=Uint16Array,ft.Buf32=Int32Array,ft.assign(ft,uu)):(ft.Buf8=Array,ft.Buf16=Array,ft.Buf32=Array,ft.assign(ft,du))};ft.setTyped(cu)});var Ll=ot(Ve=>{"use strict";var pu=Jt(),gu=4,gl=0,_l=1,_u=2;function Ye(t){for(var e=t.length;--e>=0;)t[e]=0}var mu=0,vl=1,bu=2,wu=3,xu=258,Cs=29,jn=256,Un=jn+1+Cs,He=30,Ls=19,kl=2*Un+1,Se=15,Ds=16,yu=7,Bs=256,Sl=16,Ml=17,Al=18,Is=[0,0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,0],ti=[0,0,0,0,1,1,2,2,3,3,4,4,5,5,6,6,7,7,8,8,9,9,10,10,11,11,12,12,13,13],vu=[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,2,3,7],Tl=[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15],ku=512,te=new Array((Un+2)*2);Ye(te);var Bn=new Array(He*2);Ye(Bn);var Pn=new Array(ku);Ye(Pn);var Kn=new Array(xu-wu+1);Ye(Kn);var Us=new Array(Cs);Ye(Us);var ei=new Array(He);Ye(ei);function Ns(t,e,n,r,i){this.static_tree=t,this.extra_bits=e,this.extra_base=n,this.elems=r,this.max_length=i,this.has_stree=t&&t.length}var El,Fl,Dl;function zs(t,e){this.dyn_tree=t,this.max_code=0,this.stat_desc=e}function Nl(t){return t<256?Pn[t]:Pn[256+(t>>>7)]}function $n(t,e){t.pending_buf[t.pending++]=e&255,t.pending_buf[t.pending++]=e>>>8&255}function pt(t,e,n){t.bi_valid>Ds-n?(t.bi_buf|=e<<t.bi_valid&65535,$n(t,t.bi_buf),t.bi_buf=e>>Ds-t.bi_valid,t.bi_valid+=n-Ds):(t.bi_buf|=e<<t.bi_valid&65535,t.bi_valid+=n)}function Kt(t,e,n){pt(t,n[e*2],n[e*2+1])}function zl(t,e){var n=0;do n|=t&1,t>>>=1,n<<=1;while(--e>0);return n>>>1}function Su(t){t.bi_valid===16?($n(t,t.bi_buf),t.bi_buf=0,t.bi_valid=0):t.bi_valid>=8&&(t.pending_buf[t.pending++]=t.bi_buf&255,t.bi_buf>>=8,t.bi_valid-=8)}function Mu(t,e){var n=e.dyn_tree,r=e.max_code,i=e.stat_desc.static_tree,s=e.stat_desc.has_stree,a=e.stat_desc.extra_bits,o=e.stat_desc.extra_base,h=e.stat_desc.max_length,l,c,f,d,u,g,p=0;for(d=0;d<=Se;d++)t.bl_count[d]=0;for(n[t.heap[t.heap_max]*2+1]=0,l=t.heap_max+1;l<kl;l++)c=t.heap[l],d=n[n[c*2+1]*2+1]+1,d>h&&(d=h,p++),n[c*2+1]=d,!(c>r)&&(t.bl_count[d]++,u=0,c>=o&&(u=a[c-o]),g=n[c*2],t.opt_len+=g*(d+u),s&&(t.static_len+=g*(i[c*2+1]+u)));if(p!==0){do{for(d=h-1;t.bl_count[d]===0;)d--;t.bl_count[d]--,t.bl_count[d+1]+=2,t.bl_count[h]--,p-=2}while(p>0);for(d=h;d!==0;d--)for(c=t.bl_count[d];c!==0;)f=t.heap[--l],!(f>r)&&(n[f*2+1]!==d&&(t.opt_len+=(d-n[f*2+1])*n[f*2],n[f*2+1]=d),c--)}}function Rl(t,e,n){var r=new Array(Se+1),i=0,s,a;for(s=1;s<=Se;s++)r[s]=i=i+n[s-1]<<1;for(a=0;a<=e;a++){var o=t[a*2+1];o!==0&&(t[a*2]=zl(r[o]++,o))}}function Au(){var t,e,n,r,i,s=new Array(Se+1);for(n=0,r=0;r<Cs-1;r++)for(Us[r]=n,t=0;t<1<<Is[r];t++)Kn[n++]=r;for(Kn[n-1]=r,i=0,r=0;r<16;r++)for(ei[r]=i,t=0;t<1<<ti[r];t++)Pn[i++]=r;for(i>>=7;r<He;r++)for(ei[r]=i<<7,t=0;t<1<<ti[r]-7;t++)Pn[256+i++]=r;for(e=0;e<=Se;e++)s[e]=0;for(t=0;t<=143;)te[t*2+1]=8,t++,s[8]++;for(;t<=255;)te[t*2+1]=9,t++,s[9]++;for(;t<=279;)te[t*2+1]=7,t++,s[7]++;for(;t<=287;)te[t*2+1]=8,t++,s[8]++;for(Rl(te,Un+1,s),t=0;t<He;t++)Bn[t*2+1]=5,Bn[t*2]=zl(t,5);El=new Ns(te,Is,jn+1,Un,Se),Fl=new Ns(Bn,ti,0,He,Se),Dl=new Ns(new Array(0),vu,0,Ls,yu)}function Il(t){var e;for(e=0;e<Un;e++)t.dyn_ltree[e*2]=0;for(e=0;e<He;e++)t.dyn_dtree[e*2]=0;for(e=0;e<Ls;e++)t.bl_tree[e*2]=0;t.dyn_ltree[Bs*2]=1,t.opt_len=t.static_len=0,t.last_lit=t.matches=0}function Ol(t){t.bi_valid>8?$n(t,t.bi_buf):t.bi_valid>0&&(t.pending_buf[t.pending++]=t.bi_buf),t.bi_buf=0,t.bi_valid=0}function Tu(t,e,n,r){Ol(t),r&&($n(t,n),$n(t,~n)),pu.arraySet(t.pending_buf,t.window,e,n,t.pending),t.pending+=n}function ml(t,e,n,r){var i=e*2,s=n*2;return t[i]<t[s]||t[i]===t[s]&&r[e]<=r[n]}function Rs(t,e,n){for(var r=t.heap[n],i=n<<1;i<=t.heap_len&&(i<t.heap_len&&ml(e,t.heap[i+1],t.heap[i],t.depth)&&i++,!ml(e,r,t.heap[i],t.depth));)t.heap[n]=t.heap[i],n=i,i<<=1;t.heap[n]=r}function bl(t,e,n){var r,i,s=0,a,o;if(t.last_lit!==0)do r=t.pending_buf[t.d_buf+s*2]<<8|t.pending_buf[t.d_buf+s*2+1],i=t.pending_buf[t.l_buf+s],s++,r===0?Kt(t,i,e):(a=Kn[i],Kt(t,a+jn+1,e),o=Is[a],o!==0&&(i-=Us[a],pt(t,i,o)),r--,a=Nl(r),Kt(t,a,n),o=ti[a],o!==0&&(r-=ei[a],pt(t,r,o)));while(s<t.last_lit);Kt(t,Bs,e)}function Os(t,e){var n=e.dyn_tree,r=e.stat_desc.static_tree,i=e.stat_desc.has_stree,s=e.stat_desc.elems,a,o,h=-1,l;for(t.heap_len=0,t.heap_max=kl,a=0;a<s;a++)n[a*2]!==0?(t.heap[++t.heap_len]=h=a,t.depth[a]=0):n[a*2+1]=0;for(;t.heap_len<2;)l=t.heap[++t.heap_len]=h<2?++h:0,n[l*2]=1,t.depth[l]=0,t.opt_len--,i&&(t.static_len-=r[l*2+1]);for(e.max_code=h,a=t.heap_len>>1;a>=1;a--)Rs(t,n,a);l=s;do a=t.heap[1],t.heap[1]=t.heap[t.heap_len--],Rs(t,n,1),o=t.heap[1],t.heap[--t.heap_max]=a,t.heap[--t.heap_max]=o,n[l*2]=n[a*2]+n[o*2],t.depth[l]=(t.depth[a]>=t.depth[o]?t.depth[a]:t.depth[o])+1,n[a*2+1]=n[o*2+1]=l,t.heap[1]=l++,Rs(t,n,1);while(t.heap_len>=2);t.heap[--t.heap_max]=t.heap[1],Mu(t,e),Rl(n,h,t.bl_count)}function wl(t,e,n){var r,i=-1,s,a=e[1],o=0,h=7,l=4;for(a===0&&(h=138,l=3),e[(n+1)*2+1]=65535,r=0;r<=n;r++)s=a,a=e[(r+1)*2+1],!(++o<h&&s===a)&&(o<l?t.bl_tree[s*2]+=o:s!==0?(s!==i&&t.bl_tree[s*2]++,t.bl_tree[Sl*2]++):o<=10?t.bl_tree[Ml*2]++:t.bl_tree[Al*2]++,o=0,i=s,a===0?(h=138,l=3):s===a?(h=6,l=3):(h=7,l=4))}function xl(t,e,n){var r,i=-1,s,a=e[1],o=0,h=7,l=4;for(a===0&&(h=138,l=3),r=0;r<=n;r++)if(s=a,a=e[(r+1)*2+1],!(++o<h&&s===a)){if(o<l)do Kt(t,s,t.bl_tree);while(--o!==0);else s!==0?(s!==i&&(Kt(t,s,t.bl_tree),o--),Kt(t,Sl,t.bl_tree),pt(t,o-3,2)):o<=10?(Kt(t,Ml,t.bl_tree),pt(t,o-3,3)):(Kt(t,Al,t.bl_tree),pt(t,o-11,7));o=0,i=s,a===0?(h=138,l=3):s===a?(h=6,l=3):(h=7,l=4)}}function Eu(t){var e;for(wl(t,t.dyn_ltree,t.l_desc.max_code),wl(t,t.dyn_dtree,t.d_desc.max_code),Os(t,t.bl_desc),e=Ls-1;e>=3&&t.bl_tree[Tl[e]*2+1]===0;e--);return t.opt_len+=3*(e+1)+5+5+4,e}function Fu(t,e,n,r){var i;for(pt(t,e-257,5),pt(t,n-1,5),pt(t,r-4,4),i=0;i<r;i++)pt(t,t.bl_tree[Tl[i]*2+1],3);xl(t,t.dyn_ltree,e-1),xl(t,t.dyn_dtree,n-1)}function Du(t){var e=4093624447,n;for(n=0;n<=31;n++,e>>>=1)if(e&1&&t.dyn_ltree[n*2]!==0)return gl;if(t.dyn_ltree[18]!==0||t.dyn_ltree[20]!==0||t.dyn_ltree[26]!==0)return _l;for(n=32;n<jn;n++)if(t.dyn_ltree[n*2]!==0)return _l;return gl}var yl=!1;function Nu(t){yl||(Au(),yl=!0),t.l_desc=new zs(t.dyn_ltree,El),t.d_desc=new zs(t.dyn_dtree,Fl),t.bl_desc=new zs(t.bl_tree,Dl),t.bi_buf=0,t.bi_valid=0,Il(t)}function Cl(t,e,n,r){pt(t,(mu<<1)+(r?1:0),3),Tu(t,e,n,!0)}function zu(t){pt(t,vl<<1,3),Kt(t,Bs,te),Su(t)}function Ru(t,e,n,r){var i,s,a=0;t.level>0?(t.strm.data_type===_u&&(t.strm.data_type=Du(t)),Os(t,t.l_desc),Os(t,t.d_desc),a=Eu(t),i=t.opt_len+3+7>>>3,s=t.static_len+3+7>>>3,s<=i&&(i=s)):i=s=n+5,n+4<=i&&e!==-1?Cl(t,e,n,r):t.strategy===gu||s===i?(pt(t,(vl<<1)+(r?1:0),3),bl(t,te,Bn)):(pt(t,(bu<<1)+(r?1:0),3),Fu(t,t.l_desc.max_code+1,t.d_desc.max_code+1,a+1),bl(t,t.dyn_ltree,t.dyn_dtree)),Il(t),r&&Ol(t)}function Iu(t,e,n){return t.pending_buf[t.d_buf+t.last_lit*2]=e>>>8&255,t.pending_buf[t.d_buf+t.last_lit*2+1]=e&255,t.pending_buf[t.l_buf+t.last_lit]=n&255,t.last_lit++,e===0?t.dyn_ltree[n*2]++:(t.matches++,e--,t.dyn_ltree[(Kn[n]+jn+1)*2]++,t.dyn_dtree[Nl(e)*2]++),t.last_lit===t.lit_bufsize-1}Ve._tr_init=Nu;Ve._tr_stored_block=Cl;Ve._tr_flush_block=Ru;Ve._tr_tally=Iu;Ve._tr_align=zu});var Ps=ot((jp,Bl)=>{"use strict";function Ou(t,e,n,r){for(var i=t&65535|0,s=t>>>16&65535|0,a=0;n!==0;){a=n>2e3?2e3:n,n-=a;do i=i+e[r++]|0,s=s+i|0;while(--a);i%=65521,s%=65521}return i|s<<16|0}Bl.exports=Ou});var Ks=ot((qp,Ul)=>{"use strict";function Cu(){for(var t,e=[],n=0;n<256;n++){t=n;for(var r=0;r<8;r++)t=t&1?3988292384^t>>>1:t>>>1;e[n]=t}return e}var Lu=Cu();function Bu(t,e,n,r){var i=Lu,s=r+n;t^=-1;for(var a=r;a<s;a++)t=t>>>8^i[(t^e[a])&255];return t^-1}Ul.exports=Bu});var ni=ot((Zp,Pl)=>{"use strict";Pl.exports={2:"need dictionary",1:"stream end",0:"","-1":"file error","-2":"stream error","-3":"data error","-4":"insufficient memory","-5":"buffer error","-6":"incompatible version"}});var Xl=ot(qt=>{"use strict";var ut=Jt(),At=Ll(),ql=Ps(),ae=Ks(),Uu=ni(),Ee=0,Pu=1,Ku=3,fe=4,Kl=5,jt=0,$l=1,Tt=-2,$u=-3,$s=-5,ju=-1,qu=1,ri=2,Zu=3,Hu=4,Yu=0,Vu=2,oi=8,Xu=9,Gu=15,Wu=8,Qu=29,Ju=256,qs=Ju+1+Qu,td=30,ed=19,nd=2*qs+1,rd=15,j=3,he=258,Ot=he+j+1,id=32,li=42,Zs=69,ii=73,si=91,ai=103,Me=113,Zn=666,nt=1,Hn=2,Ae=3,We=4,sd=3;function ce(t,e){return t.msg=Uu[e],e}function jl(t){return(t<<1)-(t>4?9:0)}function le(t){for(var e=t.length;--e>=0;)t[e]=0}function oe(t){var e=t.state,n=e.pending;n>t.avail_out&&(n=t.avail_out),n!==0&&(ut.arraySet(t.output,e.pending_buf,e.pending_out,n,t.next_out),t.next_out+=n,e.pending_out+=n,t.total_out+=n,t.avail_out-=n,e.pending-=n,e.pending===0&&(e.pending_out=0))}function it(t,e){At._tr_flush_block(t,t.block_start>=0?t.block_start:-1,t.strstart-t.block_start,e),t.block_start=t.strstart,oe(t.strm)}function V(t,e){t.pending_buf[t.pending++]=e}function qn(t,e){t.pending_buf[t.pending++]=e>>>8&255,t.pending_buf[t.pending++]=e&255}function ad(t,e,n,r){var i=t.avail_in;return i>r&&(i=r),i===0?0:(t.avail_in-=i,ut.arraySet(e,t.input,t.next_in,i,n),t.state.wrap===1?t.adler=ql(t.adler,e,i,n):t.state.wrap===2&&(t.adler=ae(t.adler,e,i,n)),t.next_in+=i,t.total_in+=i,i)}function Zl(t,e){var n=t.max_chain_length,r=t.strstart,i,s,a=t.prev_length,o=t.nice_match,h=t.strstart>t.w_size-Ot?t.strstart-(t.w_size-Ot):0,l=t.window,c=t.w_mask,f=t.prev,d=t.strstart+he,u=l[r+a-1],g=l[r+a];t.prev_length>=t.good_match&&(n>>=2),o>t.lookahead&&(o=t.lookahead);do if(i=e,!(l[i+a]!==g||l[i+a-1]!==u||l[i]!==l[r]||l[++i]!==l[r+1])){r+=2,i++;do;while(l[++r]===l[++i]&&l[++r]===l[++i]&&l[++r]===l[++i]&&l[++r]===l[++i]&&l[++r]===l[++i]&&l[++r]===l[++i]&&l[++r]===l[++i]&&l[++r]===l[++i]&&r<d);if(s=he-(d-r),r=d-he,s>a){if(t.match_start=e,a=s,s>=o)break;u=l[r+a-1],g=l[r+a]}}while((e=f[e&c])>h&&--n!==0);return a<=t.lookahead?a:t.lookahead}function Te(t){var e=t.w_size,n,r,i,s,a;do{if(s=t.window_size-t.lookahead-t.strstart,t.strstart>=e+(e-Ot)){ut.arraySet(t.window,t.window,e,e,0),t.match_start-=e,t.strstart-=e,t.block_start-=e,r=t.hash_size,n=r;do i=t.head[--n],t.head[n]=i>=e?i-e:0;while(--r);r=e,n=r;do i=t.prev[--n],t.prev[n]=i>=e?i-e:0;while(--r);s+=e}if(t.strm.avail_in===0)break;if(r=ad(t.strm,t.window,t.strstart+t.lookahead,s),t.lookahead+=r,t.lookahead+t.insert>=j)for(a=t.strstart-t.insert,t.ins_h=t.window[a],t.ins_h=(t.ins_h<<t.hash_shift^t.window[a+1])&t.hash_mask;t.insert&&(t.ins_h=(t.ins_h<<t.hash_shift^t.window[a+j-1])&t.hash_mask,t.prev[a&t.w_mask]=t.head[t.ins_h],t.head[t.ins_h]=a,a++,t.insert--,!(t.lookahead+t.insert<j)););}while(t.lookahead<Ot&&t.strm.avail_in!==0)}function od(t,e){var n=65535;for(n>t.pending_buf_size-5&&(n=t.pending_buf_size-5);;){if(t.lookahead<=1){if(Te(t),t.lookahead===0&&e===Ee)return nt;if(t.lookahead===0)break}t.strstart+=t.lookahead,t.lookahead=0;var r=t.block_start+n;if((t.strstart===0||t.strstart>=r)&&(t.lookahead=t.strstart-r,t.strstart=r,it(t,!1),t.strm.avail_out===0)||t.strstart-t.block_start>=t.w_size-Ot&&(it(t,!1),t.strm.avail_out===0))return nt}return t.insert=0,e===fe?(it(t,!0),t.strm.avail_out===0?Ae:We):(t.strstart>t.block_start&&(it(t,!1),t.strm.avail_out===0),nt)}function js(t,e){for(var n,r;;){if(t.lookahead<Ot){if(Te(t),t.lookahead<Ot&&e===Ee)return nt;if(t.lookahead===0)break}if(n=0,t.lookahead>=j&&(t.ins_h=(t.ins_h<<t.hash_shift^t.window[t.strstart+j-1])&t.hash_mask,n=t.prev[t.strstart&t.w_mask]=t.head[t.ins_h],t.head[t.ins_h]=t.strstart),n!==0&&t.strstart-n<=t.w_size-Ot&&(t.match_length=Zl(t,n)),t.match_length>=j)if(r=At._tr_tally(t,t.strstart-t.match_start,t.match_length-j),t.lookahead-=t.match_length,t.match_length<=t.max_lazy_match&&t.lookahead>=j){t.match_length--;do t.strstart++,t.ins_h=(t.ins_h<<t.hash_shift^t.window[t.strstart+j-1])&t.hash_mask,n=t.prev[t.strstart&t.w_mask]=t.head[t.ins_h],t.head[t.ins_h]=t.strstart;while(--t.match_length!==0);t.strstart++}else t.strstart+=t.match_length,t.match_length=0,t.ins_h=t.window[t.strstart],t.ins_h=(t.ins_h<<t.hash_shift^t.window[t.strstart+1])&t.hash_mask;else r=At._tr_tally(t,0,t.window[t.strstart]),t.lookahead--,t.strstart++;if(r&&(it(t,!1),t.strm.avail_out===0))return nt}return t.insert=t.strstart<j-1?t.strstart:j-1,e===fe?(it(t,!0),t.strm.avail_out===0?Ae:We):t.last_lit&&(it(t,!1),t.strm.avail_out===0)?nt:Hn}function Xe(t,e){for(var n,r,i;;){if(t.lookahead<Ot){if(Te(t),t.lookahead<Ot&&e===Ee)return nt;if(t.lookahead===0)break}if(n=0,t.lookahead>=j&&(t.ins_h=(t.ins_h<<t.hash_shift^t.window[t.strstart+j-1])&t.hash_mask,n=t.prev[t.strstart&t.w_mask]=t.head[t.ins_h],t.head[t.ins_h]=t.strstart),t.prev_length=t.match_length,t.prev_match=t.match_start,t.match_length=j-1,n!==0&&t.prev_length<t.max_lazy_match&&t.strstart-n<=t.w_size-Ot&&(t.match_length=Zl(t,n),t.match_length<=5&&(t.strategy===qu||t.match_length===j&&t.strstart-t.match_start>4096)&&(t.match_length=j-1)),t.prev_length>=j&&t.match_length<=t.prev_length){i=t.strstart+t.lookahead-j,r=At._tr_tally(t,t.strstart-1-t.prev_match,t.prev_length-j),t.lookahead-=t.prev_length-1,t.prev_length-=2;do++t.strstart<=i&&(t.ins_h=(t.ins_h<<t.hash_shift^t.window[t.strstart+j-1])&t.hash_mask,n=t.prev[t.strstart&t.w_mask]=t.head[t.ins_h],t.head[t.ins_h]=t.strstart);while(--t.prev_length!==0);if(t.match_available=0,t.match_length=j-1,t.strstart++,r&&(it(t,!1),t.strm.avail_out===0))return nt}else if(t.match_available){if(r=At._tr_tally(t,0,t.window[t.strstart-1]),r&&it(t,!1),t.strstart++,t.lookahead--,t.strm.avail_out===0)return nt}else t.match_available=1,t.strstart++,t.lookahead--}return t.match_available&&(r=At._tr_tally(t,0,t.window[t.strstart-1]),t.match_available=0),t.insert=t.strstart<j-1?t.strstart:j-1,e===fe?(it(t,!0),t.strm.avail_out===0?Ae:We):t.last_lit&&(it(t,!1),t.strm.avail_out===0)?nt:Hn}function ld(t,e){for(var n,r,i,s,a=t.window;;){if(t.lookahead<=he){if(Te(t),t.lookahead<=he&&e===Ee)return nt;if(t.lookahead===0)break}if(t.match_length=0,t.lookahead>=j&&t.strstart>0&&(i=t.strstart-1,r=a[i],r===a[++i]&&r===a[++i]&&r===a[++i])){s=t.strstart+he;do;while(r===a[++i]&&r===a[++i]&&r===a[++i]&&r===a[++i]&&r===a[++i]&&r===a[++i]&&r===a[++i]&&r===a[++i]&&i<s);t.match_length=he-(s-i),t.match_length>t.lookahead&&(t.match_length=t.lookahead)}if(t.match_length>=j?(n=At._tr_tally(t,1,t.match_length-j),t.lookahead-=t.match_length,t.strstart+=t.match_length,t.match_length=0):(n=At._tr_tally(t,0,t.window[t.strstart]),t.lookahead--,t.strstart++),n&&(it(t,!1),t.strm.avail_out===0))return nt}return t.insert=0,e===fe?(it(t,!0),t.strm.avail_out===0?Ae:We):t.last_lit&&(it(t,!1),t.strm.avail_out===0)?nt:Hn}function hd(t,e){for(var n;;){if(t.lookahead===0&&(Te(t),t.lookahead===0)){if(e===Ee)return nt;break}if(t.match_length=0,n=At._tr_tally(t,0,t.window[t.strstart]),t.lookahead--,t.strstart++,n&&(it(t,!1),t.strm.avail_out===0))return nt}return t.insert=0,e===fe?(it(t,!0),t.strm.avail_out===0?Ae:We):t.last_lit&&(it(t,!1),t.strm.avail_out===0)?nt:Hn}function $t(t,e,n,r,i){this.good_length=t,this.max_lazy=e,this.nice_length=n,this.max_chain=r,this.func=i}var Ge;Ge=[new $t(0,0,0,0,od),new $t(4,4,8,4,js),new $t(4,5,16,8,js),new $t(4,6,32,32,js),new $t(4,4,16,16,Xe),new $t(8,16,32,32,Xe),new $t(8,16,128,128,Xe),new $t(8,32,128,256,Xe),new $t(32,128,258,1024,Xe),new $t(32,258,258,4096,Xe)];function cd(t){t.window_size=2*t.w_size,le(t.head),t.max_lazy_match=Ge[t.level].max_lazy,t.good_match=Ge[t.level].good_length,t.nice_match=Ge[t.level].nice_length,t.max_chain_length=Ge[t.level].max_chain,t.strstart=0,t.block_start=0,t.lookahead=0,t.insert=0,t.match_length=t.prev_length=j-1,t.match_available=0,t.ins_h=0}function fd(){this.strm=null,this.status=0,this.pending_buf=null,this.pending_buf_size=0,this.pending_out=0,this.pending=0,this.wrap=0,this.gzhead=null,this.gzindex=0,this.method=oi,this.last_flush=-1,this.w_size=0,this.w_bits=0,this.w_mask=0,this.window=null,this.window_size=0,this.prev=null,this.head=null,this.ins_h=0,this.hash_size=0,this.hash_bits=0,this.hash_mask=0,this.hash_shift=0,this.block_start=0,this.match_length=0,this.prev_match=0,this.match_available=0,this.strstart=0,this.match_start=0,this.lookahead=0,this.prev_length=0,this.max_chain_length=0,this.max_lazy_match=0,this.level=0,this.strategy=0,this.good_match=0,this.nice_match=0,this.dyn_ltree=new ut.Buf16(nd*2),this.dyn_dtree=new ut.Buf16((2*td+1)*2),this.bl_tree=new ut.Buf16((2*ed+1)*2),le(this.dyn_ltree),le(this.dyn_dtree),le(this.bl_tree),this.l_desc=null,this.d_desc=null,this.bl_desc=null,this.bl_count=new ut.Buf16(rd+1),this.heap=new ut.Buf16(2*qs+1),le(this.heap),this.heap_len=0,this.heap_max=0,this.depth=new ut.Buf16(2*qs+1),le(this.depth),this.l_buf=0,this.lit_bufsize=0,this.last_lit=0,this.d_buf=0,this.opt_len=0,this.static_len=0,this.matches=0,this.insert=0,this.bi_buf=0,this.bi_valid=0}function Hl(t){var e;return!t||!t.state?ce(t,Tt):(t.total_in=t.total_out=0,t.data_type=Vu,e=t.state,e.pending=0,e.pending_out=0,e.wrap<0&&(e.wrap=-e.wrap),e.status=e.wrap?li:Me,t.adler=e.wrap===2?0:1,e.last_flush=Ee,At._tr_init(e),jt)}function Yl(t){var e=Hl(t);return e===jt&&cd(t.state),e}function ud(t,e){return!t||!t.state||t.state.wrap!==2?Tt:(t.state.gzhead=e,jt)}function Vl(t,e,n,r,i,s){if(!t)return Tt;var a=1;if(e===ju&&(e=6),r<0?(a=0,r=-r):r>15&&(a=2,r-=16),i<1||i>Xu||n!==oi||r<8||r>15||e<0||e>9||s<0||s>Hu)return ce(t,Tt);r===8&&(r=9);var o=new fd;return t.state=o,o.strm=t,o.wrap=a,o.gzhead=null,o.w_bits=r,o.w_size=1<<o.w_bits,o.w_mask=o.w_size-1,o.hash_bits=i+7,o.hash_size=1<<o.hash_bits,o.hash_mask=o.hash_size-1,o.hash_shift=~~((o.hash_bits+j-1)/j),o.window=new ut.Buf8(o.w_size*2),o.head=new ut.Buf16(o.hash_size),o.prev=new ut.Buf16(o.w_size),o.lit_bufsize=1<<i+6,o.pending_buf_size=o.lit_bufsize*4,o.pending_buf=new ut.Buf8(o.pending_buf_size),o.d_buf=1*o.lit_bufsize,o.l_buf=3*o.lit_bufsize,o.level=e,o.strategy=s,o.method=n,Yl(t)}function dd(t,e){return Vl(t,e,oi,Gu,Wu,Yu)}function pd(t,e){var n,r,i,s;if(!t||!t.state||e>Kl||e<0)return t?ce(t,Tt):Tt;if(r=t.state,!t.output||!t.input&&t.avail_in!==0||r.status===Zn&&e!==fe)return ce(t,t.avail_out===0?$s:Tt);if(r.strm=t,n=r.last_flush,r.last_flush=e,r.status===li)if(r.wrap===2)t.adler=0,V(r,31),V(r,139),V(r,8),r.gzhead?(V(r,(r.gzhead.text?1:0)+(r.gzhead.hcrc?2:0)+(r.gzhead.extra?4:0)+(r.gzhead.name?8:0)+(r.gzhead.comment?16:0)),V(r,r.gzhead.time&255),V(r,r.gzhead.time>>8&255),V(r,r.gzhead.time>>16&255),V(r,r.gzhead.time>>24&255),V(r,r.level===9?2:r.strategy>=ri||r.level<2?4:0),V(r,r.gzhead.os&255),r.gzhead.extra&&r.gzhead.extra.length&&(V(r,r.gzhead.extra.length&255),V(r,r.gzhead.extra.length>>8&255)),r.gzhead.hcrc&&(t.adler=ae(t.adler,r.pending_buf,r.pending,0)),r.gzindex=0,r.status=Zs):(V(r,0),V(r,0),V(r,0),V(r,0),V(r,0),V(r,r.level===9?2:r.strategy>=ri||r.level<2?4:0),V(r,sd),r.status=Me);else{var a=oi+(r.w_bits-8<<4)<<8,o=-1;r.strategy>=ri||r.level<2?o=0:r.level<6?o=1:r.level===6?o=2:o=3,a|=o<<6,r.strstart!==0&&(a|=id),a+=31-a%31,r.status=Me,qn(r,a),r.strstart!==0&&(qn(r,t.adler>>>16),qn(r,t.adler&65535)),t.adler=1}if(r.status===Zs)if(r.gzhead.extra){for(i=r.pending;r.gzindex<(r.gzhead.extra.length&65535)&&!(r.pending===r.pending_buf_size&&(r.gzhead.hcrc&&r.pending>i&&(t.adler=ae(t.adler,r.pending_buf,r.pending-i,i)),oe(t),i=r.pending,r.pending===r.pending_buf_size));)V(r,r.gzhead.extra[r.gzindex]&255),r.gzindex++;r.gzhead.hcrc&&r.pending>i&&(t.adler=ae(t.adler,r.pending_buf,r.pending-i,i)),r.gzindex===r.gzhead.extra.length&&(r.gzindex=0,r.status=ii)}else r.status=ii;if(r.status===ii)if(r.gzhead.name){i=r.pending;do{if(r.pending===r.pending_buf_size&&(r.gzhead.hcrc&&r.pending>i&&(t.adler=ae(t.adler,r.pending_buf,r.pending-i,i)),oe(t),i=r.pending,r.pending===r.pending_buf_size)){s=1;break}r.gzindex<r.gzhead.name.length?s=r.gzhead.name.charCodeAt(r.gzindex++)&255:s=0,V(r,s)}while(s!==0);r.gzhead.hcrc&&r.pending>i&&(t.adler=ae(t.adler,r.pending_buf,r.pending-i,i)),s===0&&(r.gzindex=0,r.status=si)}else r.status=si;if(r.status===si)if(r.gzhead.comment){i=r.pending;do{if(r.pending===r.pending_buf_size&&(r.gzhead.hcrc&&r.pending>i&&(t.adler=ae(t.adler,r.pending_buf,r.pending-i,i)),oe(t),i=r.pending,r.pending===r.pending_buf_size)){s=1;break}r.gzindex<r.gzhead.comment.length?s=r.gzhead.comment.charCodeAt(r.gzindex++)&255:s=0,V(r,s)}while(s!==0);r.gzhead.hcrc&&r.pending>i&&(t.adler=ae(t.adler,r.pending_buf,r.pending-i,i)),s===0&&(r.status=ai)}else r.status=ai;if(r.status===ai&&(r.gzhead.hcrc?(r.pending+2>r.pending_buf_size&&oe(t),r.pending+2<=r.pending_buf_size&&(V(r,t.adler&255),V(r,t.adler>>8&255),t.adler=0,r.status=Me)):r.status=Me),r.pending!==0){if(oe(t),t.avail_out===0)return r.last_flush=-1,jt}else if(t.avail_in===0&&jl(e)<=jl(n)&&e!==fe)return ce(t,$s);if(r.status===Zn&&t.avail_in!==0)return ce(t,$s);if(t.avail_in!==0||r.lookahead!==0||e!==Ee&&r.status!==Zn){var h=r.strategy===ri?hd(r,e):r.strategy===Zu?ld(r,e):Ge[r.level].func(r,e);if((h===Ae||h===We)&&(r.status=Zn),h===nt||h===Ae)return t.avail_out===0&&(r.last_flush=-1),jt;if(h===Hn&&(e===Pu?At._tr_align(r):e!==Kl&&(At._tr_stored_block(r,0,0,!1),e===Ku&&(le(r.head),r.lookahead===0&&(r.strstart=0,r.block_start=0,r.insert=0))),oe(t),t.avail_out===0))return r.last_flush=-1,jt}return e!==fe?jt:r.wrap<=0?$l:(r.wrap===2?(V(r,t.adler&255),V(r,t.adler>>8&255),V(r,t.adler>>16&255),V(r,t.adler>>24&255),V(r,t.total_in&255),V(r,t.total_in>>8&255),V(r,t.total_in>>16&255),V(r,t.total_in>>24&255)):(qn(r,t.adler>>>16),qn(r,t.adler&65535)),oe(t),r.wrap>0&&(r.wrap=-r.wrap),r.pending!==0?jt:$l)}function gd(t){var e;return!t||!t.state?Tt:(e=t.state.status,e!==li&&e!==Zs&&e!==ii&&e!==si&&e!==ai&&e!==Me&&e!==Zn?ce(t,Tt):(t.state=null,e===Me?ce(t,$u):jt))}function _d(t,e){var n=e.length,r,i,s,a,o,h,l,c;if(!t||!t.state||(r=t.state,a=r.wrap,a===2||a===1&&r.status!==li||r.lookahead))return Tt;for(a===1&&(t.adler=ql(t.adler,e,n,0)),r.wrap=0,n>=r.w_size&&(a===0&&(le(r.head),r.strstart=0,r.block_start=0,r.insert=0),c=new ut.Buf8(r.w_size),ut.arraySet(c,e,n-r.w_size,r.w_size,0),e=c,n=r.w_size),o=t.avail_in,h=t.next_in,l=t.input,t.avail_in=n,t.next_in=0,t.input=e,Te(r);r.lookahead>=j;){i=r.strstart,s=r.lookahead-(j-1);do r.ins_h=(r.ins_h<<r.hash_shift^r.window[i+j-1])&r.hash_mask,r.prev[i&r.w_mask]=r.head[r.ins_h],r.head[r.ins_h]=i,i++;while(--s);r.strstart=i,r.lookahead=j-1,Te(r)}return r.strstart+=r.lookahead,r.block_start=r.strstart,r.insert=r.lookahead,r.lookahead=0,r.match_length=r.prev_length=j-1,r.match_available=0,t.next_in=h,t.input=l,t.avail_in=o,r.wrap=a,jt}qt.deflateInit=dd;qt.deflateInit2=Vl;qt.deflateReset=Yl;qt.deflateResetKeep=Hl;qt.deflateSetHeader=ud;qt.deflate=pd;qt.deflateEnd=gd;qt.deflateSetDictionary=_d;qt.deflateInfo="pako deflate (from Nodeca project)"});var Hs=ot(Qe=>{"use strict";var hi=Jt(),Gl=!0,Wl=!0;try{String.fromCharCode.apply(null,[0])}catch{Gl=!1}try{String.fromCharCode.apply(null,new Uint8Array(1))}catch{Wl=!1}var Yn=new hi.Buf8(256);for(ee=0;ee<256;ee++)Yn[ee]=ee>=252?6:ee>=248?5:ee>=240?4:ee>=224?3:ee>=192?2:1;var ee;Yn[254]=Yn[254]=1;Qe.string2buf=function(t){var e,n,r,i,s,a=t.length,o=0;for(i=0;i<a;i++)n=t.charCodeAt(i),(n&64512)===55296&&i+1<a&&(r=t.charCodeAt(i+1),(r&64512)===56320&&(n=65536+(n-55296<<10)+(r-56320),i++)),o+=n<128?1:n<2048?2:n<65536?3:4;for(e=new hi.Buf8(o),s=0,i=0;s<o;i++)n=t.charCodeAt(i),(n&64512)===55296&&i+1<a&&(r=t.charCodeAt(i+1),(r&64512)===56320&&(n=65536+(n-55296<<10)+(r-56320),i++)),n<128?e[s++]=n:n<2048?(e[s++]=192|n>>>6,e[s++]=128|n&63):n<65536?(e[s++]=224|n>>>12,e[s++]=128|n>>>6&63,e[s++]=128|n&63):(e[s++]=240|n>>>18,e[s++]=128|n>>>12&63,e[s++]=128|n>>>6&63,e[s++]=128|n&63);return e};function Ql(t,e){if(e<65534&&(t.subarray&&Wl||!t.subarray&&Gl))return String.fromCharCode.apply(null,hi.shrinkBuf(t,e));for(var n="",r=0;r<e;r++)n+=String.fromCharCode(t[r]);return n}Qe.buf2binstring=function(t){return Ql(t,t.length)};Qe.binstring2buf=function(t){for(var e=new hi.Buf8(t.length),n=0,r=e.length;n<r;n++)e[n]=t.charCodeAt(n);return e};Qe.buf2string=function(t,e){var n,r,i,s,a=e||t.length,o=new Array(a*2);for(r=0,n=0;n<a;){if(i=t[n++],i<128){o[r++]=i;continue}if(s=Yn[i],s>4){o[r++]=65533,n+=s-1;continue}for(i&=s===2?31:s===3?15:7;s>1&&n<a;)i=i<<6|t[n++]&63,s--;if(s>1){o[r++]=65533;continue}i<65536?o[r++]=i:(i-=65536,o[r++]=55296|i>>10&1023,o[r++]=56320|i&1023)}return Ql(o,r)};Qe.utf8border=function(t,e){var n;for(e=e||t.length,e>t.length&&(e=t.length),n=e-1;n>=0&&(t[n]&192)===128;)n--;return n<0||n===0?e:n+Yn[t[n]]>e?n:e}});var Ys=ot((Vp,Jl)=>{"use strict";function md(){this.input=null,this.next_in=0,this.avail_in=0,this.total_in=0,this.output=null,this.next_out=0,this.avail_out=0,this.total_out=0,this.msg="",this.state=null,this.data_type=2,this.adler=0}Jl.exports=md});var rh=ot(Gn=>{"use strict";var Vn=Xl(),Xn=Jt(),Xs=Hs(),Gs=ni(),bd=Ys(),nh=Object.prototype.toString,wd=0,Vs=4,Je=0,th=1,eh=2,xd=-1,yd=0,vd=8;function Fe(t){if(!(this instanceof Fe))return new Fe(t);this.options=Xn.assign({level:xd,method:vd,chunkSize:16384,windowBits:15,memLevel:8,strategy:yd,to:""},t||{});var e=this.options;e.raw&&e.windowBits>0?e.windowBits=-e.windowBits:e.gzip&&e.windowBits>0&&e.windowBits<16&&(e.windowBits+=16),this.err=0,this.msg="",this.ended=!1,this.chunks=[],this.strm=new bd,this.strm.avail_out=0;var n=Vn.deflateInit2(this.strm,e.level,e.method,e.windowBits,e.memLevel,e.strategy);if(n!==Je)throw new Error(Gs[n]);if(e.header&&Vn.deflateSetHeader(this.strm,e.header),e.dictionary){var r;if(typeof e.dictionary=="string"?r=Xs.string2buf(e.dictionary):nh.call(e.dictionary)==="[object ArrayBuffer]"?r=new Uint8Array(e.dictionary):r=e.dictionary,n=Vn.deflateSetDictionary(this.strm,r),n!==Je)throw new Error(Gs[n]);this._dict_set=!0}}Fe.prototype.push=function(t,e){var n=this.strm,r=this.options.chunkSize,i,s;if(this.ended)return!1;s=e===~~e?e:e===!0?Vs:wd,typeof t=="string"?n.input=Xs.string2buf(t):nh.call(t)==="[object ArrayBuffer]"?n.input=new Uint8Array(t):n.input=t,n.next_in=0,n.avail_in=n.input.length;do{if(n.avail_out===0&&(n.output=new Xn.Buf8(r),n.next_out=0,n.avail_out=r),i=Vn.deflate(n,s),i!==th&&i!==Je)return this.onEnd(i),this.ended=!0,!1;(n.avail_out===0||n.avail_in===0&&(s===Vs||s===eh))&&(this.options.to==="string"?this.onData(Xs.buf2binstring(Xn.shrinkBuf(n.output,n.next_out))):this.onData(Xn.shrinkBuf(n.output,n.next_out)))}while((n.avail_in>0||n.avail_out===0)&&i!==th);return s===Vs?(i=Vn.deflateEnd(this.strm),this.onEnd(i),this.ended=!0,i===Je):(s===eh&&(this.onEnd(Je),n.avail_out=0),!0)};Fe.prototype.onData=function(t){this.chunks.push(t)};Fe.prototype.onEnd=function(t){t===Je&&(this.options.to==="string"?this.result=this.chunks.join(""):this.result=Xn.flattenChunks(this.chunks)),this.chunks=[],this.err=t,this.msg=this.strm.msg};function Ws(t,e){var n=new Fe(e);if(n.push(t,!0),n.err)throw n.msg||Gs[n.err];return n.result}function kd(t,e){return e=e||{},e.raw=!0,Ws(t,e)}function Sd(t,e){return e=e||{},e.gzip=!0,Ws(t,e)}Gn.Deflate=Fe;Gn.deflate=Ws;Gn.deflateRaw=kd;Gn.gzip=Sd});var sh=ot((Gp,ih)=>{"use strict";var ci=30,Md=12;ih.exports=function(e,n){var r,i,s,a,o,h,l,c,f,d,u,g,p,_,m,b,y,x,w,v,T,S,F,B,z;r=e.state,i=e.next_in,B=e.input,s=i+(e.avail_in-5),a=e.next_out,z=e.output,o=a-(n-e.avail_out),h=a+(e.avail_out-257),l=r.dmax,c=r.wsize,f=r.whave,d=r.wnext,u=r.window,g=r.hold,p=r.bits,_=r.lencode,m=r.distcode,b=(1<<r.lenbits)-1,y=(1<<r.distbits)-1;t:do{p<15&&(g+=B[i++]<<p,p+=8,g+=B[i++]<<p,p+=8),x=_[g&b];e:for(;;){if(w=x>>>24,g>>>=w,p-=w,w=x>>>16&255,w===0)z[a++]=x&65535;else if(w&16){v=x&65535,w&=15,w&&(p<w&&(g+=B[i++]<<p,p+=8),v+=g&(1<<w)-1,g>>>=w,p-=w),p<15&&(g+=B[i++]<<p,p+=8,g+=B[i++]<<p,p+=8),x=m[g&y];n:for(;;){if(w=x>>>24,g>>>=w,p-=w,w=x>>>16&255,w&16){if(T=x&65535,w&=15,p<w&&(g+=B[i++]<<p,p+=8,p<w&&(g+=B[i++]<<p,p+=8)),T+=g&(1<<w)-1,T>l){e.msg="invalid distance too far back",r.mode=ci;break t}if(g>>>=w,p-=w,w=a-o,T>w){if(w=T-w,w>f&&r.sane){e.msg="invalid distance too far back",r.mode=ci;break t}if(S=0,F=u,d===0){if(S+=c-w,w<v){v-=w;do z[a++]=u[S++];while(--w);S=a-T,F=z}}else if(d<w){if(S+=c+d-w,w-=d,w<v){v-=w;do z[a++]=u[S++];while(--w);if(S=0,d<v){w=d,v-=w;do z[a++]=u[S++];while(--w);S=a-T,F=z}}}else if(S+=d-w,w<v){v-=w;do z[a++]=u[S++];while(--w);S=a-T,F=z}for(;v>2;)z[a++]=F[S++],z[a++]=F[S++],z[a++]=F[S++],v-=3;v&&(z[a++]=F[S++],v>1&&(z[a++]=F[S++]))}else{S=a-T;do z[a++]=z[S++],z[a++]=z[S++],z[a++]=z[S++],v-=3;while(v>2);v&&(z[a++]=z[S++],v>1&&(z[a++]=z[S++]))}}else if((w&64)===0){x=m[(x&65535)+(g&(1<<w)-1)];continue n}else{e.msg="invalid distance code",r.mode=ci;break t}break}}else if((w&64)===0){x=_[(x&65535)+(g&(1<<w)-1)];continue e}else if(w&32){r.mode=Md;break t}else{e.msg="invalid literal/length code",r.mode=ci;break t}break}}while(i<s&&a<h);v=p>>3,i-=v,p-=v<<3,g&=(1<<p)-1,e.next_in=i,e.next_out=a,e.avail_in=i<s?5+(s-i):5-(i-s),e.avail_out=a<h?257+(h-a):257-(a-h),r.hold=g,r.bits=p}});var uh=ot((Wp,fh)=>{"use strict";var ah=Jt(),tn=15,oh=852,lh=592,hh=0,Qs=1,ch=2,Ad=[3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258,0,0],Td=[16,16,16,16,16,16,16,16,17,17,17,17,18,18,18,18,19,19,19,19,20,20,20,20,21,21,21,21,16,72,78],Ed=[1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577,0,0],Fd=[16,16,16,16,17,17,18,18,19,19,20,20,21,21,22,22,23,23,24,24,25,25,26,26,27,27,28,28,29,29,64,64];fh.exports=function(e,n,r,i,s,a,o,h){var l=h.bits,c=0,f=0,d=0,u=0,g=0,p=0,_=0,m=0,b=0,y=0,x,w,v,T,S,F=null,B=0,z,M=new ah.Buf16(tn+1),I=new ah.Buf16(tn+1),A=null,k=0,D,R,C;for(c=0;c<=tn;c++)M[c]=0;for(f=0;f<i;f++)M[n[r+f]]++;for(g=l,u=tn;u>=1&&M[u]===0;u--);if(g>u&&(g=u),u===0)return s[a++]=1<<24|64<<16|0,s[a++]=1<<24|64<<16|0,h.bits=1,0;for(d=1;d<u&&M[d]===0;d++);for(g<d&&(g=d),m=1,c=1;c<=tn;c++)if(m<<=1,m-=M[c],m<0)return-1;if(m>0&&(e===hh||u!==1))return-1;for(I[1]=0,c=1;c<tn;c++)I[c+1]=I[c]+M[c];for(f=0;f<i;f++)n[r+f]!==0&&(o[I[n[r+f]]++]=f);if(e===hh?(F=A=o,z=19):e===Qs?(F=Ad,B-=257,A=Td,k-=257,z=256):(F=Ed,A=Fd,z=-1),y=0,f=0,c=d,S=a,p=g,_=0,v=-1,b=1<<g,T=b-1,e===Qs&&b>oh||e===ch&&b>lh)return 1;for(;;){D=c-_,o[f]<z?(R=0,C=o[f]):o[f]>z?(R=A[k+o[f]],C=F[B+o[f]]):(R=96,C=0),x=1<<c-_,w=1<<p,d=w;do w-=x,s[S+(y>>_)+w]=D<<24|R<<16|C|0;while(w!==0);for(x=1<<c-1;y&x;)x>>=1;if(x!==0?(y&=x-1,y+=x):y=0,f++,--M[c]===0){if(c===u)break;c=n[r+o[f]]}if(c>g&&(y&T)!==v){for(_===0&&(_=g),S+=d,p=c-_,m=1<<p;p+_<u&&(m-=M[p+_],!(m<=0));)p++,m<<=1;if(b+=1<<p,e===Qs&&b>oh||e===ch&&b>lh)return 1;v=y&T,s[v]=g<<24|p<<16|S-a|0}}return y!==0&&(s[S+y]=c-_<<24|64<<16|0),h.bits=g,0}});var Yh=ot(Ct=>{"use strict";var wt=Jt(),ia=Ps(),Zt=Ks(),Dd=sh(),Wn=uh(),Nd=0,Bh=1,Uh=2,dh=4,zd=5,fi=6,De=0,Rd=1,Id=2,Et=-2,Ph=-3,sa=-4,Od=-5,ph=8,Kh=1,gh=2,_h=3,mh=4,bh=5,wh=6,xh=7,yh=8,vh=9,kh=10,pi=11,ne=12,Js=13,Sh=14,ta=15,Mh=16,Ah=17,Th=18,Eh=19,ui=20,di=21,Fh=22,Dh=23,Nh=24,zh=25,Rh=26,ea=27,Ih=28,Oh=29,W=30,aa=31,Cd=32,Ld=852,Bd=592,Ud=15,Pd=Ud;function Ch(t){return(t>>>24&255)+(t>>>8&65280)+((t&65280)<<8)+((t&255)<<24)}function Kd(){this.mode=0,this.last=!1,this.wrap=0,this.havedict=!1,this.flags=0,this.dmax=0,this.check=0,this.total=0,this.head=null,this.wbits=0,this.wsize=0,this.whave=0,this.wnext=0,this.window=null,this.hold=0,this.bits=0,this.length=0,this.offset=0,this.extra=0,this.lencode=null,this.distcode=null,this.lenbits=0,this.distbits=0,this.ncode=0,this.nlen=0,this.ndist=0,this.have=0,this.next=null,this.lens=new wt.Buf16(320),this.work=new wt.Buf16(288),this.lendyn=null,this.distdyn=null,this.sane=0,this.back=0,this.was=0}function $h(t){var e;return!t||!t.state?Et:(e=t.state,t.total_in=t.total_out=e.total=0,t.msg="",e.wrap&&(t.adler=e.wrap&1),e.mode=Kh,e.last=0,e.havedict=0,e.dmax=32768,e.head=null,e.hold=0,e.bits=0,e.lencode=e.lendyn=new wt.Buf32(Ld),e.distcode=e.distdyn=new wt.Buf32(Bd),e.sane=1,e.back=-1,De)}function jh(t){var e;return!t||!t.state?Et:(e=t.state,e.wsize=0,e.whave=0,e.wnext=0,$h(t))}function qh(t,e){var n,r;return!t||!t.state||(r=t.state,e<0?(n=0,e=-e):(n=(e>>4)+1,e<48&&(e&=15)),e&&(e<8||e>15))?Et:(r.window!==null&&r.wbits!==e&&(r.window=null),r.wrap=n,r.wbits=e,jh(t))}function Zh(t,e){var n,r;return t?(r=new Kd,t.state=r,r.window=null,n=qh(t,e),n!==De&&(t.state=null),n):Et}function $d(t){return Zh(t,Pd)}var Lh=!0,na,ra;function jd(t){if(Lh){var e;for(na=new wt.Buf32(512),ra=new wt.Buf32(32),e=0;e<144;)t.lens[e++]=8;for(;e<256;)t.lens[e++]=9;for(;e<280;)t.lens[e++]=7;for(;e<288;)t.lens[e++]=8;for(Wn(Bh,t.lens,0,288,na,0,t.work,{bits:9}),e=0;e<32;)t.lens[e++]=5;Wn(Uh,t.lens,0,32,ra,0,t.work,{bits:5}),Lh=!1}t.lencode=na,t.lenbits=9,t.distcode=ra,t.distbits=5}function Hh(t,e,n,r){var i,s=t.state;return s.window===null&&(s.wsize=1<<s.wbits,s.wnext=0,s.whave=0,s.window=new wt.Buf8(s.wsize)),r>=s.wsize?(wt.arraySet(s.window,e,n-s.wsize,s.wsize,0),s.wnext=0,s.whave=s.wsize):(i=s.wsize-s.wnext,i>r&&(i=r),wt.arraySet(s.window,e,n-r,i,s.wnext),r-=i,r?(wt.arraySet(s.window,e,n-r,r,0),s.wnext=r,s.whave=s.wsize):(s.wnext+=i,s.wnext===s.wsize&&(s.wnext=0),s.whave<s.wsize&&(s.whave+=i))),0}function qd(t,e){var n,r,i,s,a,o,h,l,c,f,d,u,g,p,_=0,m,b,y,x,w,v,T,S,F=new wt.Buf8(4),B,z,M=[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15];if(!t||!t.state||!t.output||!t.input&&t.avail_in!==0)return Et;n=t.state,n.mode===ne&&(n.mode=Js),a=t.next_out,i=t.output,h=t.avail_out,s=t.next_in,r=t.input,o=t.avail_in,l=n.hold,c=n.bits,f=o,d=h,S=De;t:for(;;)switch(n.mode){case Kh:if(n.wrap===0){n.mode=Js;break}for(;c<16;){if(o===0)break t;o--,l+=r[s++]<<c,c+=8}if(n.wrap&2&&l===35615){n.check=0,F[0]=l&255,F[1]=l>>>8&255,n.check=Zt(n.check,F,2,0),l=0,c=0,n.mode=gh;break}if(n.flags=0,n.head&&(n.head.done=!1),!(n.wrap&1)||(((l&255)<<8)+(l>>8))%31){t.msg="incorrect header check",n.mode=W;break}if((l&15)!==ph){t.msg="unknown compression method",n.mode=W;break}if(l>>>=4,c-=4,T=(l&15)+8,n.wbits===0)n.wbits=T;else if(T>n.wbits){t.msg="invalid window size",n.mode=W;break}n.dmax=1<<T,t.adler=n.check=1,n.mode=l&512?kh:ne,l=0,c=0;break;case gh:for(;c<16;){if(o===0)break t;o--,l+=r[s++]<<c,c+=8}if(n.flags=l,(n.flags&255)!==ph){t.msg="unknown compression method",n.mode=W;break}if(n.flags&57344){t.msg="unknown header flags set",n.mode=W;break}n.head&&(n.head.text=l>>8&1),n.flags&512&&(F[0]=l&255,F[1]=l>>>8&255,n.check=Zt(n.check,F,2,0)),l=0,c=0,n.mode=_h;case _h:for(;c<32;){if(o===0)break t;o--,l+=r[s++]<<c,c+=8}n.head&&(n.head.time=l),n.flags&512&&(F[0]=l&255,F[1]=l>>>8&255,F[2]=l>>>16&255,F[3]=l>>>24&255,n.check=Zt(n.check,F,4,0)),l=0,c=0,n.mode=mh;case mh:for(;c<16;){if(o===0)break t;o--,l+=r[s++]<<c,c+=8}n.head&&(n.head.xflags=l&255,n.head.os=l>>8),n.flags&512&&(F[0]=l&255,F[1]=l>>>8&255,n.check=Zt(n.check,F,2,0)),l=0,c=0,n.mode=bh;case bh:if(n.flags&1024){for(;c<16;){if(o===0)break t;o--,l+=r[s++]<<c,c+=8}n.length=l,n.head&&(n.head.extra_len=l),n.flags&512&&(F[0]=l&255,F[1]=l>>>8&255,n.check=Zt(n.check,F,2,0)),l=0,c=0}else n.head&&(n.head.extra=null);n.mode=wh;case wh:if(n.flags&1024&&(u=n.length,u>o&&(u=o),u&&(n.head&&(T=n.head.extra_len-n.length,n.head.extra||(n.head.extra=new Array(n.head.extra_len)),wt.arraySet(n.head.extra,r,s,u,T)),n.flags&512&&(n.check=Zt(n.check,r,u,s)),o-=u,s+=u,n.length-=u),n.length))break t;n.length=0,n.mode=xh;case xh:if(n.flags&2048){if(o===0)break t;u=0;do T=r[s+u++],n.head&&T&&n.length<65536&&(n.head.name+=String.fromCharCode(T));while(T&&u<o);if(n.flags&512&&(n.check=Zt(n.check,r,u,s)),o-=u,s+=u,T)break t}else n.head&&(n.head.name=null);n.length=0,n.mode=yh;case yh:if(n.flags&4096){if(o===0)break t;u=0;do T=r[s+u++],n.head&&T&&n.length<65536&&(n.head.comment+=String.fromCharCode(T));while(T&&u<o);if(n.flags&512&&(n.check=Zt(n.check,r,u,s)),o-=u,s+=u,T)break t}else n.head&&(n.head.comment=null);n.mode=vh;case vh:if(n.flags&512){for(;c<16;){if(o===0)break t;o--,l+=r[s++]<<c,c+=8}if(l!==(n.check&65535)){t.msg="header crc mismatch",n.mode=W;break}l=0,c=0}n.head&&(n.head.hcrc=n.flags>>9&1,n.head.done=!0),t.adler=n.check=0,n.mode=ne;break;case kh:for(;c<32;){if(o===0)break t;o--,l+=r[s++]<<c,c+=8}t.adler=n.check=Ch(l),l=0,c=0,n.mode=pi;case pi:if(n.havedict===0)return t.next_out=a,t.avail_out=h,t.next_in=s,t.avail_in=o,n.hold=l,n.bits=c,Id;t.adler=n.check=1,n.mode=ne;case ne:if(e===zd||e===fi)break t;case Js:if(n.last){l>>>=c&7,c-=c&7,n.mode=ea;break}for(;c<3;){if(o===0)break t;o--,l+=r[s++]<<c,c+=8}switch(n.last=l&1,l>>>=1,c-=1,l&3){case 0:n.mode=Sh;break;case 1:if(jd(n),n.mode=ui,e===fi){l>>>=2,c-=2;break t}break;case 2:n.mode=Ah;break;case 3:t.msg="invalid block type",n.mode=W}l>>>=2,c-=2;break;case Sh:for(l>>>=c&7,c-=c&7;c<32;){if(o===0)break t;o--,l+=r[s++]<<c,c+=8}if((l&65535)!==(l>>>16^65535)){t.msg="invalid stored block lengths",n.mode=W;break}if(n.length=l&65535,l=0,c=0,n.mode=ta,e===fi)break t;case ta:n.mode=Mh;case Mh:if(u=n.length,u){if(u>o&&(u=o),u>h&&(u=h),u===0)break t;wt.arraySet(i,r,s,u,a),o-=u,s+=u,h-=u,a+=u,n.length-=u;break}n.mode=ne;break;case Ah:for(;c<14;){if(o===0)break t;o--,l+=r[s++]<<c,c+=8}if(n.nlen=(l&31)+257,l>>>=5,c-=5,n.ndist=(l&31)+1,l>>>=5,c-=5,n.ncode=(l&15)+4,l>>>=4,c-=4,n.nlen>286||n.ndist>30){t.msg="too many length or distance symbols",n.mode=W;break}n.have=0,n.mode=Th;case Th:for(;n.have<n.ncode;){for(;c<3;){if(o===0)break t;o--,l+=r[s++]<<c,c+=8}n.lens[M[n.have++]]=l&7,l>>>=3,c-=3}for(;n.have<19;)n.lens[M[n.have++]]=0;if(n.lencode=n.lendyn,n.lenbits=7,B={bits:n.lenbits},S=Wn(Nd,n.lens,0,19,n.lencode,0,n.work,B),n.lenbits=B.bits,S){t.msg="invalid code lengths set",n.mode=W;break}n.have=0,n.mode=Eh;case Eh:for(;n.have<n.nlen+n.ndist;){for(;_=n.lencode[l&(1<<n.lenbits)-1],m=_>>>24,b=_>>>16&255,y=_&65535,!(m<=c);){if(o===0)break t;o--,l+=r[s++]<<c,c+=8}if(y<16)l>>>=m,c-=m,n.lens[n.have++]=y;else{if(y===16){for(z=m+2;c<z;){if(o===0)break t;o--,l+=r[s++]<<c,c+=8}if(l>>>=m,c-=m,n.have===0){t.msg="invalid bit length repeat",n.mode=W;break}T=n.lens[n.have-1],u=3+(l&3),l>>>=2,c-=2}else if(y===17){for(z=m+3;c<z;){if(o===0)break t;o--,l+=r[s++]<<c,c+=8}l>>>=m,c-=m,T=0,u=3+(l&7),l>>>=3,c-=3}else{for(z=m+7;c<z;){if(o===0)break t;o--,l+=r[s++]<<c,c+=8}l>>>=m,c-=m,T=0,u=11+(l&127),l>>>=7,c-=7}if(n.have+u>n.nlen+n.ndist){t.msg="invalid bit length repeat",n.mode=W;break}for(;u--;)n.lens[n.have++]=T}}if(n.mode===W)break;if(n.lens[256]===0){t.msg="invalid code -- missing end-of-block",n.mode=W;break}if(n.lenbits=9,B={bits:n.lenbits},S=Wn(Bh,n.lens,0,n.nlen,n.lencode,0,n.work,B),n.lenbits=B.bits,S){t.msg="invalid literal/lengths set",n.mode=W;break}if(n.distbits=6,n.distcode=n.distdyn,B={bits:n.distbits},S=Wn(Uh,n.lens,n.nlen,n.ndist,n.distcode,0,n.work,B),n.distbits=B.bits,S){t.msg="invalid distances set",n.mode=W;break}if(n.mode=ui,e===fi)break t;case ui:n.mode=di;case di:if(o>=6&&h>=258){t.next_out=a,t.avail_out=h,t.next_in=s,t.avail_in=o,n.hold=l,n.bits=c,Dd(t,d),a=t.next_out,i=t.output,h=t.avail_out,s=t.next_in,r=t.input,o=t.avail_in,l=n.hold,c=n.bits,n.mode===ne&&(n.back=-1);break}for(n.back=0;_=n.lencode[l&(1<<n.lenbits)-1],m=_>>>24,b=_>>>16&255,y=_&65535,!(m<=c);){if(o===0)break t;o--,l+=r[s++]<<c,c+=8}if(b&&(b&240)===0){for(x=m,w=b,v=y;_=n.lencode[v+((l&(1<<x+w)-1)>>x)],m=_>>>24,b=_>>>16&255,y=_&65535,!(x+m<=c);){if(o===0)break t;o--,l+=r[s++]<<c,c+=8}l>>>=x,c-=x,n.back+=x}if(l>>>=m,c-=m,n.back+=m,n.length=y,b===0){n.mode=Rh;break}if(b&32){n.back=-1,n.mode=ne;break}if(b&64){t.msg="invalid literal/length code",n.mode=W;break}n.extra=b&15,n.mode=Fh;case Fh:if(n.extra){for(z=n.extra;c<z;){if(o===0)break t;o--,l+=r[s++]<<c,c+=8}n.length+=l&(1<<n.extra)-1,l>>>=n.extra,c-=n.extra,n.back+=n.extra}n.was=n.length,n.mode=Dh;case Dh:for(;_=n.distcode[l&(1<<n.distbits)-1],m=_>>>24,b=_>>>16&255,y=_&65535,!(m<=c);){if(o===0)break t;o--,l+=r[s++]<<c,c+=8}if((b&240)===0){for(x=m,w=b,v=y;_=n.distcode[v+((l&(1<<x+w)-1)>>x)],m=_>>>24,b=_>>>16&255,y=_&65535,!(x+m<=c);){if(o===0)break t;o--,l+=r[s++]<<c,c+=8}l>>>=x,c-=x,n.back+=x}if(l>>>=m,c-=m,n.back+=m,b&64){t.msg="invalid distance code",n.mode=W;break}n.offset=y,n.extra=b&15,n.mode=Nh;case Nh:if(n.extra){for(z=n.extra;c<z;){if(o===0)break t;o--,l+=r[s++]<<c,c+=8}n.offset+=l&(1<<n.extra)-1,l>>>=n.extra,c-=n.extra,n.back+=n.extra}if(n.offset>n.dmax){t.msg="invalid distance too far back",n.mode=W;break}n.mode=zh;case zh:if(h===0)break t;if(u=d-h,n.offset>u){if(u=n.offset-u,u>n.whave&&n.sane){t.msg="invalid distance too far back",n.mode=W;break}u>n.wnext?(u-=n.wnext,g=n.wsize-u):g=n.wnext-u,u>n.length&&(u=n.length),p=n.window}else p=i,g=a-n.offset,u=n.length;u>h&&(u=h),h-=u,n.length-=u;do i[a++]=p[g++];while(--u);n.length===0&&(n.mode=di);break;case Rh:if(h===0)break t;i[a++]=n.length,h--,n.mode=di;break;case ea:if(n.wrap){for(;c<32;){if(o===0)break t;o--,l|=r[s++]<<c,c+=8}if(d-=h,t.total_out+=d,n.total+=d,d&&(t.adler=n.check=n.flags?Zt(n.check,i,d,a-d):ia(n.check,i,d,a-d)),d=h,(n.flags?l:Ch(l))!==n.check){t.msg="incorrect data check",n.mode=W;break}l=0,c=0}n.mode=Ih;case Ih:if(n.wrap&&n.flags){for(;c<32;){if(o===0)break t;o--,l+=r[s++]<<c,c+=8}if(l!==(n.total&4294967295)){t.msg="incorrect length check",n.mode=W;break}l=0,c=0}n.mode=Oh;case Oh:S=Rd;break t;case W:S=Ph;break t;case aa:return sa;case Cd:default:return Et}return t.next_out=a,t.avail_out=h,t.next_in=s,t.avail_in=o,n.hold=l,n.bits=c,(n.wsize||d!==t.avail_out&&n.mode<W&&(n.mode<ea||e!==dh))&&Hh(t,t.output,t.next_out,d-t.avail_out)?(n.mode=aa,sa):(f-=t.avail_in,d-=t.avail_out,t.total_in+=f,t.total_out+=d,n.total+=d,n.wrap&&d&&(t.adler=n.check=n.flags?Zt(n.check,i,d,t.next_out-d):ia(n.check,i,d,t.next_out-d)),t.data_type=n.bits+(n.last?64:0)+(n.mode===ne?128:0)+(n.mode===ui||n.mode===ta?256:0),(f===0&&d===0||e===dh)&&S===De&&(S=Od),S)}function Zd(t){if(!t||!t.state)return Et;var e=t.state;return e.window&&(e.window=null),t.state=null,De}function Hd(t,e){var n;return!t||!t.state||(n=t.state,(n.wrap&2)===0)?Et:(n.head=e,e.done=!1,De)}function Yd(t,e){var n=e.length,r,i,s;return!t||!t.state||(r=t.state,r.wrap!==0&&r.mode!==pi)?Et:r.mode===pi&&(i=1,i=ia(i,e,n,0),i!==r.check)?Ph:(s=Hh(t,e,n,n),s?(r.mode=aa,sa):(r.havedict=1,De))}Ct.inflateReset=jh;Ct.inflateReset2=qh;Ct.inflateResetKeep=$h;Ct.inflateInit=$d;Ct.inflateInit2=Zh;Ct.inflate=qd;Ct.inflateEnd=Zd;Ct.inflateGetHeader=Hd;Ct.inflateSetDictionary=Yd;Ct.inflateInfo="pako inflate (from Nodeca project)"});var oa=ot((Jp,Vh)=>{"use strict";Vh.exports={Z_NO_FLUSH:0,Z_PARTIAL_FLUSH:1,Z_SYNC_FLUSH:2,Z_FULL_FLUSH:3,Z_FINISH:4,Z_BLOCK:5,Z_TREES:6,Z_OK:0,Z_STREAM_END:1,Z_NEED_DICT:2,Z_ERRNO:-1,Z_STREAM_ERROR:-2,Z_DATA_ERROR:-3,Z_BUF_ERROR:-5,Z_NO_COMPRESSION:0,Z_BEST_SPEED:1,Z_BEST_COMPRESSION:9,Z_DEFAULT_COMPRESSION:-1,Z_FILTERED:1,Z_HUFFMAN_ONLY:2,Z_RLE:3,Z_FIXED:4,Z_DEFAULT_STRATEGY:0,Z_BINARY:0,Z_TEXT:1,Z_UNKNOWN:2,Z_DEFLATED:8}});var Gh=ot((tg,Xh)=>{"use strict";function Vd(){this.text=0,this.time=0,this.xflags=0,this.os=0,this.extra=null,this.extra_len=0,this.name="",this.comment="",this.hcrc=0,this.done=!1}Xh.exports=Vd});var Qh=ot(Jn=>{"use strict";var en=Yh(),Qn=Jt(),gi=Hs(),Q=oa(),la=ni(),Xd=Ys(),Gd=Gh(),Wh=Object.prototype.toString;function Ne(t){if(!(this instanceof Ne))return new Ne(t);this.options=Qn.assign({chunkSize:16384,windowBits:0,to:""},t||{});var e=this.options;e.raw&&e.windowBits>=0&&e.windowBits<16&&(e.windowBits=-e.windowBits,e.windowBits===0&&(e.windowBits=-15)),e.windowBits>=0&&e.windowBits<16&&!(t&&t.windowBits)&&(e.windowBits+=32),e.windowBits>15&&e.windowBits<48&&(e.windowBits&15)===0&&(e.windowBits|=15),this.err=0,this.msg="",this.ended=!1,this.chunks=[],this.strm=new Xd,this.strm.avail_out=0;var n=en.inflateInit2(this.strm,e.windowBits);if(n!==Q.Z_OK)throw new Error(la[n]);if(this.header=new Gd,en.inflateGetHeader(this.strm,this.header),e.dictionary&&(typeof e.dictionary=="string"?e.dictionary=gi.string2buf(e.dictionary):Wh.call(e.dictionary)==="[object ArrayBuffer]"&&(e.dictionary=new Uint8Array(e.dictionary)),e.raw&&(n=en.inflateSetDictionary(this.strm,e.dictionary),n!==Q.Z_OK)))throw new Error(la[n])}Ne.prototype.push=function(t,e){var n=this.strm,r=this.options.chunkSize,i=this.options.dictionary,s,a,o,h,l,c=!1;if(this.ended)return!1;a=e===~~e?e:e===!0?Q.Z_FINISH:Q.Z_NO_FLUSH,typeof t=="string"?n.input=gi.binstring2buf(t):Wh.call(t)==="[object ArrayBuffer]"?n.input=new Uint8Array(t):n.input=t,n.next_in=0,n.avail_in=n.input.length;do{if(n.avail_out===0&&(n.output=new Qn.Buf8(r),n.next_out=0,n.avail_out=r),s=en.inflate(n,Q.Z_NO_FLUSH),s===Q.Z_NEED_DICT&&i&&(s=en.inflateSetDictionary(this.strm,i)),s===Q.Z_BUF_ERROR&&c===!0&&(s=Q.Z_OK,c=!1),s!==Q.Z_STREAM_END&&s!==Q.Z_OK)return this.onEnd(s),this.ended=!0,!1;n.next_out&&(n.avail_out===0||s===Q.Z_STREAM_END||n.avail_in===0&&(a===Q.Z_FINISH||a===Q.Z_SYNC_FLUSH))&&(this.options.to==="string"?(o=gi.utf8border(n.output,n.next_out),h=n.next_out-o,l=gi.buf2string(n.output,o),n.next_out=h,n.avail_out=r-h,h&&Qn.arraySet(n.output,n.output,o,h,0),this.onData(l)):this.onData(Qn.shrinkBuf(n.output,n.next_out))),n.avail_in===0&&n.avail_out===0&&(c=!0)}while((n.avail_in>0||n.avail_out===0)&&s!==Q.Z_STREAM_END);return s===Q.Z_STREAM_END&&(a=Q.Z_FINISH),a===Q.Z_FINISH?(s=en.inflateEnd(this.strm),this.onEnd(s),this.ended=!0,s===Q.Z_OK):(a===Q.Z_SYNC_FLUSH&&(this.onEnd(Q.Z_OK),n.avail_out=0),!0)};Ne.prototype.onData=function(t){this.chunks.push(t)};Ne.prototype.onEnd=function(t){t===Q.Z_OK&&(this.options.to==="string"?this.result=this.chunks.join(""):this.result=Qn.flattenChunks(this.chunks)),this.chunks=[],this.err=t,this.msg=this.strm.msg};function ha(t,e){var n=new Ne(e);if(n.push(t,!0),n.err)throw n.msg||la[n.err];return n.result}function Wd(t,e){return e=e||{},e.raw=!0,ha(t,e)}Jn.Inflate=Ne;Jn.inflate=ha;Jn.inflateRaw=Wd;Jn.ungzip=ha});var nn=ot((ng,tc)=>{"use strict";var Qd=Jt().assign,Jd=rh(),t0=Qh(),e0=oa(),Jh={};Qd(Jh,Jd,t0,e0);tc.exports=Jh});var wf=new TextEncoder,xf=new TextDecoder("utf-8",{fatal:!0}),U=class extends Error{constructor(e,n="decode"){super(e),this.kind=n}},Ar=null,Y=null;async function mo(t){Ar||(Ar=await WebAssembly.compile(t),Y=new WebAssembly.Instance(Ar,{}).exports)}function bo(){return new WebAssembly.Instance(Ar,{}).exports}function lt(t,e){let n=t.tmark(),r=()=>new Uint8Array(t.memory.buffer),i={put(s){let a=t.talloc(s.length||1);if(!a)throw new Error("Arbeitsspeicher reicht nicht");return r().set(s,a),a},out(s){let a=t.talloc(s||1);if(!a)throw new Error("Arbeitsspeicher reicht nicht");return a},get(s,a){return r().slice(s,s+a)},wipe(s,a){r().fill(0,s,s+a)}};try{return e(i)}finally{t.treset(n)}}var E=(...t)=>{let e=0;for(let i of t)e+=i.length;let n=new Uint8Array(e),r=0;for(let i of t)n.set(i,r),r+=i.length;return n},N=t=>wf.encode(t),Rt=t=>xf.decode(t),K=t=>Array.from(t,e=>e.toString(16).padStart(2,"0")).join(""),kn=t=>Uint8Array.from(t.match(/../g)||[],e=>parseInt(e,16));function Z(t){let e=new Uint8Array(t);for(let n=0;n<t;n+=65536)crypto.getRandomValues(e.subarray(n,n+65536));return e}function yf(t){let e=4294967296-4294967296%t,n=new Uint32Array(1);for(;;)if(crypto.getRandomValues(n),n[0]<e)return n[0]%t}var wn=t=>Uint8Array.of(t>>>24,t>>>16&255,t>>>8&255,t&255);function wo(t){let e=new Uint8Array(8);return new DataView(e.buffer).setBigUint64(0,BigInt(t)),e}var Rr=(t,e)=>{let n=new Uint8Array(t.length);for(let r=0;r<t.length;r++)n[r]=t[r]^e[r];return n},Ji=(t,e)=>{if(t.length!==e.length)return!1;let n=0;for(let r=0;r<t.length;r++)n|=t[r]^e[r];return n===0},mt=t=>lt(Y,e=>{let n=e.out(32);return Y.sha256(e.put(t),t.length,n),e.get(n,32)}),Be=t=>lt(Y,e=>{let n=e.out(64);return Y.sha512(e.put(t),t.length,n),e.get(n,64)}),xo=(t,e)=>lt(Y,n=>{let r=n.out(64);return Y.hmac_sha512(n.put(t),t.length,n.put(e),e.length,r),n.get(r,64)}),yo=(t,e)=>lt(Y,n=>{let r=n.out(32);return Y.hmac_sha256(n.put(t),t.length,n.put(e),e.length,r),n.get(r,32)}),ct=(t,e,n,r)=>lt(Y,i=>{let s=i.out(r);return Y.hkdf_sha512(i.put(t),t.length,i.put(e),e.length,i.put(n),n.length,s,r),i.get(s,r)}),rt=(t,e)=>lt(Y,n=>{let r=n.out(e);return Y.shake256(n.put(t),t.length,r,e),n.get(r,e)}),vo=(t,e)=>lt(Y,n=>{let r=n.out(e);return Y.shake128(n.put(t),t.length,r,e),n.get(r,e)}),Ir=t=>lt(Y,e=>{let n=e.out(32);return Y.sha3_256(e.put(t),t.length,n),e.get(n,32)}),ko=t=>lt(Y,e=>{let n=e.out(64);return Y.sha3_512(e.put(t),t.length,n),e.get(n,64)}),vt=(t,e,n,r)=>lt(Y,i=>{let s=i.out(t.length+16);return Y.xc_enc(i.put(t),t.length,i.put(e),e.length,i.put(n),i.put(r),s),i.get(s,t.length+16)}),kt=(t,e,n,r)=>lt(Y,i=>{if(t.length<16)return null;let s=i.out(t.length-16);return Y.xc_dec(i.put(t),t.length,i.put(e),e.length,i.put(n),i.put(r),s)===0?i.get(s,t.length-16):null}),Fr=class{constructor(e){this.X=Y,this.ctx=new Uint8Array(0),lt(Y,n=>{let r=n.out(Y.hmac512_size());Y.hmac512_init(r,n.put(e),e.length),this.ctx=n.get(r,Y.hmac512_size())})}update(e){return lt(Y,n=>{let r=n.put(this.ctx);Y.hmac512_update(r,n.put(e),e.length),this.ctx=n.get(r,this.ctx.length)}),this}digest(){return lt(Y,e=>{let n=e.put(this.ctx),r=e.out(64);return Y.hmac512_final(n,r),e.get(r,64)})}};function Sn(t,e,n,r,i,s){let a=bo();return lt(a,o=>{let h=o.out(s);if(a.argon2id(o.put(t),t.length,o.put(e),e.length,n,r,i,h,s)!==0)throw new U(`Argon2id (${r>>10} MiB) braucht mehr freien Arbeitsspeicher.`,"mem");return o.get(h,s)})}function vf(t,e,n,r,i,s){let a=bo();return lt(a,o=>{let h=o.out(s);if(a.scrypt(o.put(t),t.length,o.put(e),e.length,n,r,i,h,s)!==0)throw new U("scrypt braucht mehr freien Arbeitsspeicher.","mem");return o.get(h,s)})}async function Or(t,e,n){let r=await crypto.subtle.importKey("raw",t,"AES-CTR",!1,["encrypt"]);return new Uint8Array(await crypto.subtle.encrypt({name:"AES-CTR",counter:e,length:128},r,n))}function re(...t){return E(...t.flatMap(e=>[wn(e.length),e]))}var Pt=t=>N((t||"").normalize("NFKC")),Gt=class{constructor(e,n=""){this.prefix=E(N("Tropfen3/KeyStream|"),re(N(n),e)),this.ctr=0,this.buf=new Uint8Array(0),this.pos=0}take(e){for(;this.buf.length-this.pos<e;){let r=rt(E(this.prefix,wo(this.ctr)),272);this.ctr++,this.buf=E(this.buf.subarray(this.pos),r),this.pos=0}let n=this.buf.subarray(this.pos,this.pos+e);return this.pos+=e,n}randbelow(e){let n=4294967296-4294967296%e;for(;;){let r=this.take(4),i=(r[0]<<24|r[1]<<16|r[2]<<8|r[3])>>>0;if(i<n)return i%e}}shuffle(e){for(let n=e.length-1;n>0;n--){let r=this.randbelow(n+1),i=e[n];e[n]=e[r],e[r]=i}}},kf=[2,128e3,4],Sf=[1<<17,8,1],Mf=[4,327680,4],Af=[1<<17,8,1];function So(t,e,n,r,i){let s=Sn(re(n,t),e,r[0],r[1],r[2],64),a=vf(re(n,s,t),e,i[0],i[1],i[2],64);return ct(E(s,a),e,E(N("Tropfen3/kdf|"),n),64)}var be=new Map;function ye(t,e){let n=t+"\\0"+e;if(be.has(n))return be.get(n);let r=N("Tropfen3/"+t),i=So(Pt(e),mt(E(r,N("/salt"))).slice(0,16),r,kf,Sf);return be.size>32&&be.delete(be.keys().next().value),be.set(n,i),i}function Mo(){be.clear(),xe.clear(),we.clear()}function ve(t){if(!t)return null;let e=t.trim();for(let n of["hex:","datei:"])if(e.toLowerCase().startsWith(n)){let r=e.slice(n.length).replace(/\\s+/g,"");if(/[^0-9a-fA-F]/.test(r))throw new U(`Zusatzschl\\xFCssel: nach \\u201E${n}\\u201C d\\xFCrfen nur Hex-Zeichen (0\\u20139, a\\u2013f) folgen.`,"input");if(r.length!==128)throw new U(`Zusatzschl\\xFCssel: nach \\u201E${n}\\u201C m\\xFCssen genau 128 Hex-Zeichen (64 Byte) folgen, gefunden: ${r.length}.`,"input");return kn(r)}return Be(E(N("Tropfen3/S3/zusatz|"),Pt(t)))}function Mn(t,e){return Be(E(N("Tropfen3/S3/secret|"),re(Pt(t),e?E(Uint8Array.of(1),e):Uint8Array.of(0))))}var Vi="qwertzuiopasdfghjklyxcvbnm234567",Ao=new Map(Array.from(Vi,(t,e)=>[t,e]));function Cr(t){let e=t.length*8;if(!e)return"";let n=Math.ceil(e/5),r="",i=0,s=0;for(let a of t){for(i=i<<8|a,s+=8;s>=5;)s-=5,r+=Vi[i>>>s&31];i&=(1<<s)-1}if(s&&(r+=Vi[i<<5-s&31]),r.length!==n)throw new Error("b32");return r}function ts(t,e=!0){let n=[];for(let h of t){let l=Ao.get(h);if(l!==void 0)n.push(l);else{if(/\\s/u.test(h)||e)continue;throw new U(`Ung\\xFCltiges QWERTZ32-Zeichen: ${h}`)}}let r=Math.floor(n.length*5/8),i=new Uint8Array(r),s=0,a=0,o=0;for(let h of n)s=s<<5|h,a+=5,a>=8&&(a-=8,o<r&&(i[o++]=s>>>a&255)),s&=(1<<a)-1;return i}var An="\\u21E7",Tf={a:"\\u2698",b:"\\u26B1",c:"\\u269A",d:"\\u2697",e:"\\u2693",f:"\\u26BF",g:"\\u2696",h:"\\u269B",i:"\\u2727",j:"\\u2732",k:"\\u2691",l:"\\u2736",m:"\\u26A1",n:"\\u2737",o:"\\u27C1",p:"\\u273A",q:"\\u2739",r:"\\u2735",s:"\\u{13080}",t:"\\u25C7",u:"\\u2726",v:"\\u2B24",w:"\\u2B25",x:"\\u2B23",y:"\\u25CC",z:"\\u25C6"},Ef={\\u00E4:"\\u{1F701}",\\u00F6:"\\u{1F704}",\\u00FC:"\\u{1F706}",\\u00DF:"\\u{1D516}"},Ff={0:"\\u24FF",1:"\\u2460",2:"\\u2461",3:"\\u2462",4:"\\u2463",5:"\\u2464",6:"\\u2465",7:"\\u2466",8:"\\u2467",9:"\\u2468"},xn=new Map([...Object.entries(Tf),...Object.entries(Ef)]),Tr=new Map([...xn].map(([t,e])=>[e,t])),Dr=new Map(Object.entries(Ff)),To=new Map([...Dr].map(([t,e])=>[e,t])),Er=[...xn.values()],Zi=[...Dr.values()],fo=Array.from("qwertzuiopasdfghjklyxcvbnm"),Df=new Set([An,...Tr.keys(),...To.keys()]),Eo=new Set(Er),Xi=t=>t.length===1&&(t>="a"&&t<="z"||t>="A"&&t<="Z"),Ce=t=>t.length===1&&t>="A"&&t<="Z",Fo=t=>t==="\\xDF"?"\\u1E9E":t.toUpperCase(),Hi=t=>(t%26+26)%26;function Nf(t){let e=Array.from(t),n=[...new Set(e.filter(i=>Df.has(i)))].sort();if(n.length)throw new U("Der Text enth\\xE4lt reservierte Tropfen-Symbole, die beim Decodieren nicht von verschl\\xFCsselten Zeichen unterscheidbar w\\xE4ren: "+n.join(" "),"input");let r="";for(let i of e){let s=i.toLowerCase();xn.has(s)?i===s?r+=xn.get(s):i===Fo(s)?r+=An+xn.get(s):r+=i:Dr.has(i)?r+=Dr.get(i):r+=i}return r}function zf(t){let e=Array.from(t),n="";for(let r=0;r<e.length;){if(e[r]===An&&r+1<e.length&&Tr.has(e[r+1])){n+=Fo(Tr.get(e[r+1])),r+=2;continue}n+=Tr.get(e[r])??To.get(e[r])??e[r],r++}return n}function Do(t){if(!t||!t.aktiv)return 0;let e=(t.datum||"").trim(),n=e.match(/^(\\d{4})-(\\d{2})-(\\d{2})(?:\\s+\\d{1,2}:\\d{2}(?::\\d{2})?)?$/),r,i,s;if(n)r=+n[1],i=+n[2],s=+n[3];else if(n=e.match(/^(\\d{1,2})\\.(\\d{1,2})\\.(\\d{4})(?:\\s+\\d{1,2}:\\d{2}(?::\\d{2})?)?$/))r=+n[3],i=+n[2],s=+n[1];else throw new U("Kalender ist aktiv, aber das Datum ist nicht lesbar (YYYY-MM-DD oder DD.MM.YYYY).","input");let a=Date.UTC(r,i-1,s),o=new Date(a);if(o.getUTCFullYear()!==r||o.getUTCMonth()!==i-1||o.getUTCDate()!==s)throw new U("Kalender: ung\\xFCltiges Datum.","input");return Math.round(a/864e5)+719163}function No(t){let e=[],n=[],r=null;for(let i of t){let s=Xi(i);r===null&&(r=s),s===r?n.push(i):(e.push([r,n]),n=[i],r=s)}return n.length&&e.push([r,n]),e}function zo(t){let e=[];for(let n=0;n+1<t.length;n+=2)e.push([t[n].toLowerCase(),t[n+1].toLowerCase(),Ce(t[n]),Ce(t[n+1])]);return t.length%2&&e.push([t[t.length-1].toLowerCase(),null,Ce(t[t.length-1]),!1]),e}function Ro(t){let e="";for(let[n,r,i,s]of t)e+=i?n.toUpperCase():n,r!==null&&(e+=s?r.toUpperCase():r);return e}var uo=N("Tropfen3/S1"),we=new Map,Gi=class{constructor(e,n){let r=c=>ct(e,uo,re(uo,N(c),N(String(n))),32);this.day=n;let i=new Gt(r("1b-perm")),s=Er.slice();i.shuffle(s);let a=Zi.slice();i.shuffle(a),this.permEnc=new Map([...Er.map((c,f)=>[c,s[f]]),...Zi.map((c,f)=>[c,a[f]])]),this.permDec=new Map([...this.permEnc].map(([c,f])=>[f,c]));let o=n%26;this.alph=fo.slice(o).concat(fo.slice(0,o)),this.L2I=new Map(this.alph.map((c,f)=>[c,f]));let h=[];for(let c of this.alph)for(let f of this.alph)h.push(c+f);new Gt(r("1c-digraph")).shuffle(h),this.digEnc=new Map(Er.concat(Zi).map((c,f)=>[c,h[f]])),this.digDec=new Map([...this.digEnc].map(([c,f])=>[f,c]));let l=new Gt(r("1d-feistel"));this.F=[];for(let c=0;c<10;c++){let f=[];for(let d=0;d<26;d++)f.push(l.randbelow(26));this.F.push(f)}this.kTrans=r("1d-transpo"),this.kMask=r("1d-mask")}};function Rf(t,e){let n=K(t)+":"+e;return we.has(n)||(we.size>16&&we.delete(we.keys().next().value),we.set(n,new Gi(t,e))),we.get(n)}function If(t,e){let n="";for(let r=0;r<t.length;){let i=t[r];if(i===An&&r+1<t.length&&Eo.has(t[r+1])){let s=e.get(t[r+1]);n+=s[0].toUpperCase()+s[1],r+=2;continue}n+=e.get(i)??i,r++}return n}function Of(t,e,n){let r="";for(let i=0;i<t.length;){let s=t[i];if(Xi(s)){if(i+1<t.length&&Xi(t[i+1])){let a=e.get((s+t[i+1]).toLowerCase());if(a!==void 0&&!Ce(t[i+1])&&!(Ce(s)&&!Eo.has(a))){Ce(s)&&(r+=An),r+=a,i+=2;continue}}if(n)throw new U("1c: ung\\xFCltiger Digraph","integrity")}r+=s,i++}return r}function Io(t,e){let n=5+e.randbelow(8),r=Math.ceil(t/n),i=t%n||n,s=Array.from({length:n},(o,h)=>h);e.shuffle(s);let a=Array.from({length:n},(o,h)=>h<i?r:r-1);return{cols:n,rows:r,full:i,perm:s,heights:a}}function Cf(t,e){let{alph:n,L2I:r,F:i}=e,s="",a=0;for(let[o,h]of No(Array.from(t))){if(!o){s+=h.join("");continue}let l=[],c=[];for(let[g,p,_,m]of zo(h)){if(p===null){c.push([g,p,_,m]);continue}let b=r.get(g),y=r.get(p);for(let x of i){let w=y;y=(b+x[y])%26,b=w}l.push([n[b],n[y],_,m])}let f=l.length;if(f){let{cols:g,perm:p,heights:_}=Io(f,new Gt(e.kTrans,`chunk=${a}|n=${f}`)),m=[];for(let b of p)for(let y=0;y<_[b];y++)m.push(l[y*g+b]);l=m}let d=new Gt(e.kMask,`chunk=${a}`),u=[];for(let[g,p,_]of l){let m=d.randbelow(2)?3:2,b=d.randbelow(26),y=d.randbelow(26);u.push([n[(r.get(g)+b)%26],n[(r.get(p)+y)%26],_,m===3]);for(let x=1;x<m;x++){let w=n[d.randbelow(26)],v=n[d.randbelow(26)];u.push([w,v,!1,!1])}}s+=Ro(u.concat(c)),a++}return s}function Lf(t,e,n){let{alph:r,L2I:i,F:s}=e,a="",o=0;for(let[h,l]of No(Array.from(t))){if(!h){a+=l.join("");continue}let c=zo(l),f=new Gt(e.kMask,`chunk=${o}`),d=[],u=[];for(let _=0;_<c.length;){let[m,b,y,x]=c[_];if(b===null){u.push(c[_]),_++;continue}let w=f.randbelow(2)?3:2,v=x?3:2,T=f.randbelow(26),S=f.randbelow(26);if(d.push([r[Hi(i.get(m)-T)],r[Hi(i.get(b)-S)],y,!1]),n){let F=c.slice(_+1,_+v);if(v!==w||F.length!==v-1||F.some(B=>B[1]===null||B[2]||B[3]))throw new U("1d: Struktur passt nicht","integrity")}for(let F=1;F<v;F++)f.randbelow(26),f.randbelow(26);_+=v}if(n&&u.length)throw new U("1d: unerwartetes Restzeichen","integrity");let g=d.length;if(g){let{cols:_,rows:m,full:b,perm:y,heights:x}=Io(g,new Gt(e.kTrans,`chunk=${o}|n=${g}`)),w=new Array(_),v=0;for(let S of y)w[S]=d.slice(v,v+x[S]),v+=x[S];let T=[];for(let S=0;S<m;S++)for(let F=0;F<(S<m-1?_:b);F++)T.push(w[F][S]);d=T}let p=[];for(let[_,m,b]of d){let y=i.get(_),x=i.get(m);for(let w=s.length-1;w>=0;w--){let v=y;y=Hi(x-s[w][y]),x=v}p.push([r[y],r[x],b,!1])}a+=Ro(p.concat(u)),o++}return a}function Oo(t,e){let n=Nf(t);return n=Array.from(n,r=>e.permEnc.get(r)??r),n=If(n,e.digEnc),Cf(n,e)}function Wi(t,e,n=!1){let r=Lf(t,e,n);return r=Of(Array.from(r),e.digDec,n),r=Array.from(r,i=>e.permDec.get(i)??i).join(""),zf(r)}var es=N("Tropfen3/S2|XChaCha20-Poly1305|HKDF-SHA512(Wurzel,Nonce)"),Co=(t,e)=>ct(t,e,E(es,N("|msg")),32);function Bf(t,e){let n=Z(24),r=8+yf(57),i=E(Uint8Array.of(3,r),Z(r),N(t));return E(n,vt(i,es,n,Co(e,n)))}function Lo(t,e){if(t.length<42)throw new U("S2: zu kurz");let n=t.subarray(0,24),r=kt(t.subarray(24),es,n,Co(e,n));if(!r)throw new U("S2: Pr\\xFCfung fehlgeschlagen \\u2013 Master S2 falsch oder Text besch\\xE4digt.","auth");if(r[0]!==3||r.length<2+r[1])throw new U("S2: unbekanntes Innenformat");try{return Rt(r.subarray(2+r[1]))}catch{throw new U("S2: Innenformat ung\\xFCltig (UTF-8)")}}var yn=N("Tropfen3/S3|Argon2id(t=4,m=320MiB,p=4)+scrypt(N=2^17,r=8)|HKDF-SHA512|SHAKE256>XChaCha20-Poly1305>AES-256-CTR|HMAC-SHA512-256"),Qi=152,xe=new Map;function ns(t,e){let n=K(t)+K(e);if(xe.has(n))return xe.get(n);let r=So(t,e,N("Tropfen3/S3"),Mf,Af),i=(a,o)=>ct(r,e,E(yn,N("|"+a)),o),s={aead:i("aead",32),shake:i("shake",32),aes:i("aes",32),mac:i("mac",64)};return xe.size>16&&xe.delete(xe.keys().next().value),xe.set(n,s),s}var Bo=t=>t>=Qi+16+256&&(t-Qi-16)%256===0;function Yi(t){let e=0;for(;t;)e+=t&1,t>>=1;return e}function Uo(t){let e=t.subarray(0,32),n=t.subarray(32,64),r=t.subarray(64,96),i=new Uint8Array(32),s=0;for(let a=0;a<32;a++)i[a]=e[a]&n[a]|e[a]&r[a]|n[a]&r[a],s+=Yi(e[a]^n[a])+Yi(e[a]^r[a])+Yi(n[a]^r[a]);return{salt:i,diff:s}}var Po=(t,e,n)=>rt(E(N("Tropfen3/S3/shake|"),t,e),n);async function Uf(t,e){let n=Z(32),r=Z(24),i=ns(e,n),s=E(N("T3"),wn(t.length),t);s=E(s,new Uint8Array((256-s.length%256)%256));let a=Rr(s,Po(i.shake,r,s.length)),o=vt(a,E(yn,n),r,i.aead),h=await Or(i.aes,r.subarray(0,16),o),l=xo(i.mac,E(yn,n,r,h)).subarray(0,32),c=E(n,n,n,r,l,h),f=await Ko(c,e);if(!Ji(f,t))throw new Error("S3: interner Selbsttest fehlgeschlagen.");return c}async function Ko(t,e){if(!Bo(t.length))throw new U("S3: Die L\\xE4nge passt zu keinem S3-Text.");let{salt:n,diff:r}=Uo(t);if(r>96)throw new U("S3: Salt-Kopien widersprechen sich (kein S3-Text oder stark besch\\xE4digt).");let i=t.subarray(96,120),s=t.subarray(120,152),a=t.subarray(152),o=ns(e,n),h=xo(o.mac,E(yn,n,i,a)).subarray(0,32);if(!Ji(h,s))throw new U("S3: Pr\\xFCfsumme (HMAC-SHA-512) passt nicht \\u2013 Master S3 oder Zusatzschl\\xFCssel falsch, oder der Text wurde ver\\xE4ndert.","auth");let l=kt(await Or(o.aes,i.subarray(0,16),a),E(yn,n),i,o.aead);if(!l)throw new U("S3: HMAC stimmt, aber Poly1305 nicht \\u2013 Daten gezielt manipuliert?","auth");let c=Rr(l,Po(o.shake,i,l.length)),f=(c[2]<<24|c[3]<<16|c[4]<<8|c[5])>>>0;if(c[0]!==84||c[1]!==51||6+f>c.length||c.subarray(6+f).some(d=>d))throw new U("S3: Innenformat ung\\xFCltig.");return c.slice(6,6+f)}function Lr(t){let e=ve(t.s3_zusatzschluessel||""),n=K(mt(E(N("Tropfen3/fingerprint|"),re(Pt(t.s1_master),Pt(t.s2_master),Pt(t.s3_master),e||new Uint8Array(0)))));return[0,4,8,12].map(r=>n.slice(r,r+4).toUpperCase()).join("-")}function po(t){return JSON.stringify(t)}function vn(t,e,n=0,r=!1){if(t==null)return"null";if(t===!0)return"true";if(t===!1)return"false";if(typeof t=="number")return Number.isInteger(t),String(t);if(typeof t=="string")return po(t);let i=e==null?"":`\n`+" ".repeat(e*(n+1)),s=e==null?"":`\n`+" ".repeat(e*n),a=e==null?r?",":", ":",";if(Array.isArray(t))return t.length?"["+t.map(l=>i+vn(l,e,n+1,r)).join(a)+s+"]":"[]";let o=Object.keys(t);r&&(o=o.sort());let h=e==null&&r?":":": ";return o.length?"{"+o.map(l=>i+po(l)+h+vn(t[l],e,n+1,r)).join(a)+s+"}":"{}"}function Pf(t){let e={};for(let n of Object.keys(t))n!=="pruefsumme"&&(e[n]=t[n]);return K(mt(E(N("Tropfen3/bundle|"),N(vn(e,null,0,!0))))).slice(0,16)}function Kf(){let t=new Date,e=n=>String(n).padStart(2,"0");return`${t.getFullYear()}-${e(t.getMonth()+1)}-${e(t.getDate())}T${e(t.getHours())}:${e(t.getMinutes())}:${e(t.getSeconds())}`}function Tn(t){let e={format:"Tropfen-Schluesselbund",version:4,erstellt:Kf(),s1_master:t.s1_master,s2_master:t.s2_master,s3_master:t.s3_master,s3_zusatzschluessel:t.s3_zusatzschluessel||"",kalender:t.kalender?{aktiv:!!t.kalender.aktiv,datum:t.kalender.datum||""}:null,audio:null,fingerabdruck:Lr(t)};return t.name&&(e.name=t.name),e.pruefsumme=Pf(e),vn(e,2)+`\n`}function Ue(t,e=""){let n;try{n=JSON.parse(t.replace(/^\uFEFF/,""))}catch{throw new U("Schl\\xFCsselbund ist kein g\\xFCltiges JSON.","input")}if(!n||typeof n!="object"||n.format!=="Tropfen-Schluesselbund")throw new U("Das ist kein Tropfen-Schl\\xFCsselbund (Feld \\u201Eformat\\u201C fehlt oder ist falsch).","input");let r=(a,o)=>{if(!(a in n))throw new U(`Schl\\xFCsselbund unvollst\\xE4ndig: Feld \\u201E${a}\\u201C fehlt.`,"input");if(n[a]===null&&o)return"";if(typeof n[a]!="string")throw new U(`Schl\\xFCsselbund: Feld \\u201E${a}\\u201C muss Text sein.`,"input");return n[a]};if(n.version!==3&&n.version!==4)throw new U(`Schl\\xFCsselbund-Version ${n.version} wird nicht unterst\\xFCtzt (3 oder 4).`,"input");let i={s1_master:r("s1_master"),s2_master:r("s2_master")};if(n.version===3){i.s3_master=r("s3_passphrase");let a=r("s3_zusatzschluessel",!0);i.s3_zusatzschluessel=a?"hex:"+a:""}else i.s3_master=r("s3_master"),i.s3_zusatzschluessel=r("s3_zusatzschluessel");ve(i.s3_zusatzschluessel);let s=n.kalender;if(i.kalender=null,s!=null){if(typeof s!="object"||typeof s.aktiv!="boolean"||typeof s.datum!="string")throw new U("Schl\\xFCsselbund: \\u201Ekalender\\u201C ung\\xFCltig.","input");i.kalender={aktiv:s.aktiv,datum:s.datum},s.aktiv&&Do(i.kalender)}return i.name=typeof n.name=="string"&&n.name.trim()?n.name.trim().slice(0,60):e,i.fingerabdruck=Lr(i),i.warn=n.fingerabdruck&&n.fingerabdruck!==i.fingerabdruck?`Gespeicherter Fingerabdruck ${n.fingerabdruck} \\u2260 berechneter ${i.fingerabdruck}.`:null,i}function $o(t,e){if(e===1)return t.length;let n=106+N(t).length,r=e===3?Qi+16+256*Math.ceil((6+n)/256):n;return Math.ceil(r*8/5)}function Nr(t){return Rf(ye("S1",t.s1_master),Do(t.kalender))}function jo(t,e){return Oo(t,Nr(e))}async function En(t,e,n=3){if(!t)throw new U("Eingabe ist leer.","input");let r=Nr(e),i=Oo(t,r);if(Wi(i,r,!0)!==t)throw new Error("Selbsttest S1 fehlgeschlagen \\u2013 der Text w\\xE4re nicht exakt wiederherstellbar.");if(n<2)return i;let s=ye("S2",e.s2_master),a=Bf(i,s);if(Lo(a,s)!==i)throw new Error("Selbsttest S2 fehlgeschlagen.");let o=n===3?await Uf(a,Mn(e.s3_master,ve(e.s3_zusatzschluessel))):a;return Cr(o)}function go(t){let e=(t||"").trim();if(e.length<80||/[A-Z]/.test(e))return!1;for(let n of e)if(!Ao.has(n)&&!/\\s/.test(n))return!1;return/[2-7]/.test(e)}async function Fn(t,e,n=!0){let r=(t||"").trim();if(!r)throw new U("Eingabe ist leer.","input");let i=null;if(go(r)){let s=ts(r.toLowerCase(),!0),a=null,o=2;if(Bo(s.length)&&Uo(s).diff<=96)try{a=await Ko(s,Mn(e.s3_master,ve(e.s3_zusatzschluessel))),o=3}catch(h){i=h}try{let h=Lo(a||s,ye("S2",e.s2_master));try{return{plain:Wi(h,Nr(e),!0),stage:o}}catch{throw new U("S2 stimmt, aber S1 passt nicht \\u2013 Master S1 oder Kalender falsch.","auth")}}catch(h){(!i||a)&&(i=h)}}if(n&&!go(r))try{return{plain:Wi(t,Nr(e),!0),stage:1}}catch{i||(i=new U("Passt zu keinem Schl\\xFCssel dieses Schl\\xFCsselbunds (S1/S2/S3).","auth"))}throw i||new U("Kein Tropfen-Text.")}var Le=N("Tropfen3.4/Datei"),bn=1<<20,zt=t=>wo(t),zr=(t,e,n)=>E(t,zt(e),Uint8Array.of(n?1:0));function qo(t,e,n,r,i){let s={stage:t,k2:ct(ye("S2",e.s2_master),n,E(Le,N("/S2")),32)};if(t===3){let a=ns(Mn(e.s3_master,ve(e.s3_zusatzschluessel)),r),o=(h,l,c)=>ct(h,i,E(Le,N("/S3|"+l)),c);s.aead=o(a.aead,"aead",32),s.shake=o(a.shake,"shake",32),s.aes=o(a.aes,"aes",32),s.mac=o(a.mac,"mac",64),s.n3=i}return s}async function $f(t,e,n,r,i,s){let a=vt(i,zr(s,n,r),E(e.subarray(0,16),zt(n)),t.k2);if(t.stage===3){let o=rt(E(t.shake,t.n3,zt(n)),a.length),h=vt(Rr(a,o),zr(s,n,r),E(t.n3.subarray(0,16),zt(n)),t.aead);a=await Or(t.aes,mt(E(t.n3,zt(n))).subarray(0,16),h)}return a}async function jf(t,e,n,r,i,s){if(t.stage===3){let a=await Or(t.aes,mt(E(t.n3,zt(n))).subarray(0,16),i),o=kt(a,zr(s,n,r),E(t.n3.subarray(0,16),zt(n)),t.aead);if(!o)return null;i=Rr(o,rt(E(t.shake,t.n3,zt(n)),o.length))}return kt(i,zr(s,n,r),E(e.subarray(0,16),zt(n)),t.k2)}async function Zo(t,e,n){let r=t.writable.getWriter();r.write(e).catch(()=>{}),r.close().catch(()=>{});let i=t.readable.getReader(),s=[],a=0;for(;;){let{value:o,done:h}=await i.read();if(h)break;if(a+=o.length,n&&a>n)throw i.cancel().catch(()=>{}),new U("Block zu gro\\xDF (besch\\xE4digt).");s.push(o)}return E(...s)}var _o=t=>Zo(new CompressionStream("deflate"),t),qf=(t,e)=>Zo(new DecompressionStream("deflate"),t,e),Zf=/\\.(zip|7z|rar|gz|xz|bz2|zst|jpe?g|png|gif|webp|avif|heic|mp4|mkv|webm|mov|avi|m4v|mp3|ogg|opus|m4a|aac|flac|pdf|docx|xlsx|pptx|odt|apk|jar|trpf)$/i;async function Br(t,e,n,r,i={}){if(n!==2&&n!==3)throw new U("Dateien: Stufe 2 oder 3.","input");let s=i.compress;if(s==null)if(s=!Zf.test(e||""),s&&t.length){let x=t.subarray(0,262144);s=(await _o(x)).length<.9*x.length}else s=!1;let a=Z(24),o=n===3?Z(32):new Uint8Array(0),h=n===3?Z(24):new Uint8Array(0),l=E(N("TRPF"),Uint8Array.of(1,n,s?1:0,0),wn(bn),a,o,h),c=Be(E(Le,N("/head|"),l)).subarray(0,32),f=qo(n,r,a,o,h),d={name:(e||"datei.bin").split(/[\\\\/]/).pop(),size:t.length,mtime:Math.floor((i.mtime??Date.now())/1e3),typ:i.typ||"",komprimiert:!!s};i.metaExtra&&Object.assign(d,i.metaExtra);let u=N(vn(d,null));if(u=E(u,new Uint8Array((64-u.length%64)%64).fill(32)),u.length>65536)throw new U("Datei: Metadaten zu gro\\xDF.","input");let g=n===3?new Fr(f.mac).update(E(Le,N("/mac|"),l)):null,p=[l],_=async(x,w,v)=>{let T=await $f(f,a,x,w,v,c),S=E(wn(T.length),T);p.push(S),g&&g.update(S)},m=Math.ceil(t.length/bn);await _(0,m===0,u);let b=1;for(let x=0;x<t.length;x+=bn,b++){let w=t.subarray(x,x+bn);await _(b,x+bn>=t.length,s?await _o(w):w),i.onProgress&&i.onProgress(Math.min(1,(x+w.length)/t.length))}let y=wn(0);return p.push(y),g&&(g.update(E(y,zt(b))),p.push(g.digest().subarray(0,32))),E(...p)}async function Ur(t,e,n={}){if(t.length<12||Rt(t.subarray(0,4))!=="TRPF")throw new U("Das ist keine Tropfen-Datei (.trpf): Kennung \\u201ETRPF\\u201C fehlt.");let r=t[4],i=t[5],s=t[6];if(r!==1)throw new U(`Tropfen-Datei Version ${r} wird nicht unterst\\xFCtzt.`);if(i!==2&&i!==3||s&-2)throw new U("Tropfen-Datei: Kopf besch\\xE4digt.");let a=new DataView(t.buffer,t.byteOffset,t.byteLength),o=a.getUint32(8);if(o<1024||o>64<<20)throw new U("Tropfen-Datei: Blockgr\\xF6\\xDFe ung\\xFCltig.");let h=36+(i===3?56:0);if(t.length<h)throw new U("Tropfen-Datei: Kopf abgeschnitten.");let l=t.subarray(0,h),c=t.subarray(12,36),f=i===3?t.subarray(36,68):null,d=i===3?t.subarray(68,92):null,u=Be(E(Le,N("/head|"),l)).subarray(0,32),g=qo(i,e,c,f,d),p=i===3?new Fr(g.mac).update(E(Le,N("/mac|"),l)):null,_=o+Math.floor(o/100)+1024+32,m=h,b=()=>{if(m+4>t.length)throw new U("Tropfen-Datei ist abgeschnitten (Ende fehlt).");let M=t.subarray(m,m+4),I=a.getUint32(m);if(m+=4,I===0)return p&&p.update(M),null;if(I>_)throw new U("Tropfen-Datei: Blockl\\xE4nge ung\\xFCltig (Datei besch\\xE4digt).");if(m+I>t.length)throw new U("Tropfen-Datei ist abgeschnitten (Ende fehlt).");let A=t.subarray(m,m+I);return m+=I,p&&p.update(E(M,A)),A},y=async(M,I,A)=>{let k=await jf(g,c,M,A,I,u);if(k)return k;throw M===0?new U("Tropfen-Datei: Pr\\xFCfung fehlgeschlagen \\u2013 "+(i===2?"Master S2":"Master S2, Master S3 oder Zusatzschl\\xFCssel")+" falsch, oder die Datei ist besch\\xE4digt.","auth"):new U(`Tropfen-Datei: Block ${M} ist besch\\xE4digt oder ver\\xE4ndert (Pr\\xFCfsumme falsch).`)},x=b();if(!x)throw new U("Tropfen-Datei: keine Metadaten (besch\\xE4digt).");let w=b(),v=await y(0,x,w===null),T;try{if(T=JSON.parse(Rt(v)),typeof T.size!="number")throw 0}catch{throw new U("Tropfen-Datei: Metadaten unlesbar.")}let S=String(T.name||"").split(/[\\\\/]/).pop().trim()||"entschluesselt.bin";S=Array.from(S,M=>\'<>:"/\\\\|?*\\0\'.includes(M)||M.charCodeAt(0)<32?"_":M).join("").slice(0,200),(S==="."||S===".."||!S)&&(S="entschluesselt.bin");let F=[],B=1,z=0;for(x=w;x!==null;){w=b();let M=await y(B,x,w===null);if(s&1)try{M=await qf(M,o)}catch(I){throw I instanceof U?I:new U(`Tropfen-Datei: Block ${B} l\\xE4sst sich nicht entpacken.`)}if(F.push(M),z+=M.length,B++,z>T.size)throw new U("Tropfen-Datei: mehr Daten als angegeben (ver\\xE4ndert).");n.onProgress&&n.onProgress(T.size?z/T.size:1),x=w}if(p){p.update(zt(B));let M=t.subarray(m,m+32);if(m+=32,M.length!==32||!Ji(p.digest().subarray(0,32),M))throw new U("Tropfen-Datei: Gesamtpr\\xFCfung (HMAC-SHA-512) fehlgeschlagen \\u2013 Datei ver\\xE4ndert.")}if(m!==t.length)throw new U("Tropfen-Datei: Daten nach dem Ende (ver\\xE4ndert oder zusammengeklebt).");if(z!==T.size)throw new U("Tropfen-Datei: Gr\\xF6\\xDFe stimmt nicht (abgeschnitten oder ver\\xE4ndert).");return{name:S,size:T.size,mtime:T.mtime,typ:T.typ||"",stage:i,data:E(...F)}}function Ho(t,e=[]){let n=[],r=o=>N(o),i=(o,h)=>N(o.toString(8).padStart(h-1,"0")+"\\0");function s(o,h,l,c){let f=new Uint8Array(512),d=(m,b)=>f.set(m.subarray(0,Math.min(m.length,512-b)),b),u=r(o),g=/^[\\x20-\\x7e]*$/.test(o),p=null;if(u.length>100||!g||h>8589934591){let m=b=>{let y=` ${b}\n`,x=r(y).length,w=x+String(x).length;return String(w).length!==String(w-String(x).length).length&&w++,`${w}${y}`};p=r(m(`path=${o}`)+(h>8589934591?m(`size=${h}`):""))}d(r(g&&u.length<=100?o:o.replace(/[^\\x20-\\x7e]/g,"_").slice(-99)),0),d(i(c==="5"?493:420,8),100),d(i(0,8),108),d(i(0,8),116),d(i(h>8589934591?0:h,12),124),d(i(Math.max(0,Math.floor(l)),12),136),f.fill(32,148,156),f[156]=c.charCodeAt(0),d(r("ustar\\0"),257),d(r("00"),263);let _=0;for(let m of f)_+=m;return d(N(_.toString(8).padStart(6,"0")+"\\0 "),148),{h:f,pax:p}}let a=(o,h,l,c)=>{let{h:f,pax:d}=s(o,h.length,l,c);if(d){let u=s("././@PaxHeader",d.length,l,"x").h;n.push(u,d,new Uint8Array((512-d.length%512)%512))}n.push(f,h,new Uint8Array((512-h.length%512)%512))};for(let o of e)a(o.path.replace(/\\/?$/,"/"),new Uint8Array(0),o.mtime||Date.now()/1e3,"5");for(let o of t)a(o.path,o.data,o.mtime||Date.now()/1e3,"0");return n.push(new Uint8Array(1024)),E(...n)}var is=class{constructor(e){this.seed=e,this.ctr=0,this.buf=new Uint8Array(0),this.pos=0}u32(){if(this.pos+4>this.buf.length){let r=new Uint8Array(8);new DataView(r.buffer).setBigUint64(0,BigInt(this.ctr)),this.buf=rt(E(this.seed,r),4096),this.ctr++,this.pos=0}let e=this.buf,n=this.pos;return this.pos+=4,(e[n]<<24|e[n+1]<<16|e[n+2]<<8|e[n+3])>>>0}},Hf=(t,e)=>{for(;e;){let n=t%e;t=e,e=n}return t},ss=class{constructor(e,n,r=4){this.n=e,this.k=n;let i=this.m=e-n,s=new is(N(`Tropfen/LDPC/IRA/v1|${e}|${n}|${r}|`)),a=new Float64Array(i),o=new Set;for(let p=0;p<i-1;p++)o.add(p*i+p+1);let h=[],l=[],c=new Float64Array(i),f=new Uint8Array(i);for(let p=0;p<n;p++){let _=[];for(let m=0;m<r;m++){let b=s.u32()%i;for(;Hf(b,i)!==1||b===0;)b=(b+1)%i;let y=s.u32()%i;for(let w=0;w<i;w++)c[w]=a[w]*i+(w*b+y)%i;f.fill(0);let x=-1;for(;;){let w=-1,v=1/0;for(let S=0;S<i;S++)!f[S]&&c[S]<v&&(v=c[S],w=S);if(w<0)throw new Error("LDPC-Konstruktion: keine Zeile frei");let T=w;if(!_.includes(T)&&!_.some(S=>o.has(Math.min(T,S)*i+Math.max(T,S)))){x=T;break}f[T]=1}_.push(x)}for(let m=0;m<_.length;m++)for(let b=m+1;b<_.length;b++)o.add(Math.min(_[m],_[b])*i+Math.max(_[m],_[b]));for(let m of _)a[m]++,h.push(p),l.push(m)}for(let p=0;p<i;p++)h.push(n+p),l.push(p),p+1<i&&(h.push(n+p),l.push(p+1));let d=h.map((p,_)=>_).sort((p,_)=>l[p]-l[_]||h[p]-h[_]),u=d.length;this.eVar=Int32Array.from(d,p=>h[p]),this.eChk=Int32Array.from(d,p=>l[p]),this.cStart=new Int32Array(i+1);for(let p=0;p<u;p++)this.cStart[this.eChk[p]+1]++;for(let p=0;p<i;p++)this.cStart[p+1]+=this.cStart[p];this.vStart=new Int32Array(e+1);for(let p=0;p<u;p++)this.vStart[this.eVar[p]+1]++;for(let p=0;p<e;p++)this.vStart[p+1]+=this.vStart[p];this.vEdges=new Int32Array(u);let g=this.vStart.slice(0,e);for(let p=0;p<u;p++)this.vEdges[g[this.eVar[p]]++]=p}encode(e){let{n,k:r,m:i}=this,s=new Uint8Array(n);s.set(e.subarray(0,r));let a=new Uint8Array(i);for(let h=0;h<i;h++){let l=0;for(let c=this.cStart[h];c<this.cStart[h+1];c++){let f=this.eVar[c];f<r&&(l^=e[f])}a[h]=l}let o=0;for(let h=0;h<i;h++)o^=a[h],s[r+h]=o;return s}decode(e,n=60){let{n:r,m:i}=this,s=this.eVar.length,a=Float64Array.from(e),o=Float64Array.from(e),h=new Float64Array(s),l=new Float64Array(s),c=new Float64Array(s),f=()=>{for(let g=0;g<i;g++){let p=0;for(let _=this.cStart[g];_<this.cStart[g+1];_++)o[this.eVar[_]]<0&&(p^=1);if(p)return!1}return!0},d=!1;for(let g=0;g<=n;g++){if(f()){d=!0;break}if(g===n)break;for(let p=0;p<i;p++){let _=this.cStart[p],m=this.cStart[p+1],b=0,y=0;for(let x=_;x<m;x++){let w=o[this.eVar[x]]-h[x];l[x]=w;let v=Math.abs(w);v=v<1e-7?1e-7:v>30?30:v;let T=-Math.log(Math.tanh(v*.5));c[x]=T,b+=T,w<0&&(y^=1)}for(let x=_;x<m;x++){let w=b-c[x];w=w<1e-7?1e-7:w>30?30:w;let v=-Math.log(Math.tanh(w*.5));h[x]=y^(l[x]<0?1:0)?-v:v}}for(let p=0;p<r;p++){let _=a[p];for(let m=this.vStart[p];m<this.vStart[p+1];m++)_+=h[this.vEdges[m]];o[p]=_}}let u=new Uint8Array(r);for(let g=0;g<r;g++)u[g]=o[g]<0?1:0;return{hard:u,ok:d,post:o}}},rs=new Map;function Dn(t,e,n=4){let r=`${t}|${e}|${n}`;return rs.has(r)||rs.set(r,new ss(t,e,n)),rs.get(r)}var Nn=new Map;function Yf(t){let e=Nn.get(t);if(!e){e={c:new Float64Array(t/2),s:new Float64Array(t/2),rev:new Uint32Array(t)};for(let r=0;r<t/2;r++)e.c[r]=Math.cos(2*Math.PI*r/t),e.s[r]=Math.sin(2*Math.PI*r/t);let n=Math.log2(t)|0;for(let r=0;r<t;r++){let i=0,s=r;for(let a=0;a<n;a++)i=i<<1|s&1,s>>=1;e.rev[r]=i}Nn.size>24&&Nn.delete(Nn.keys().next().value),Nn.set(t,e)}return e}function Kr(t,e,n=!1){let r=t.length;if(r<=1)return;let{c:i,s,rev:a}=Yf(r);for(let h=0;h<r;h++){let l=a[h];if(l>h){let c=t[h];t[h]=t[l],t[l]=c,c=e[h],e[h]=e[l],e[l]=c}}let o=n?1:-1;for(let h=2;h<=r;h<<=1){let l=h>>1,c=r/h;for(let f=0;f<r;f+=h)for(let d=0,u=0;d<l;d++,u+=c){let g=i[u],p=o*s[u],_=f+d,m=_+l,b=t[m]*g-e[m]*p,y=t[m]*p+e[m]*g;t[m]=t[_]-b,e[m]=e[_]-y,t[_]+=b,e[_]+=y}}}var Vf=t=>{let e=1;for(;e<t;)e<<=1;return e};function as(t){let e=[];for(let n of[4,2,3,5,7])for(;t%n===0;)e.push(n),t/=n;return t===1?e:null}function os(t){for(let e=Math.max(1,t);;e++)if(as(e))return e}function Xf(t,e,n){let r=t.length,i=as(r),s=n?1:-1,a=new Float64Array(r),o=new Float64Array(r);for(let p=0;p<r;p++){let _=2*Math.PI*p/r;a[p]=Math.cos(_),o[p]=s*Math.sin(_)}let h=new Float64Array(r),l=new Float64Array(r),c=new Float64Array(r),f=new Float64Array(r),d=new Float64Array(8),u=new Float64Array(8);function g(p,_,m,b,y,x,w,v,T){if(m===1){y[w]=t[p],x[w]=e[p];return}let S=i[b],F=m/S,B=r/m,z=r/S;for(let M=0;M<S;M++)g(p+M*_,_*S,F,b+1,v,T,w+M*F,y,x);for(let M=0;M<F;M++){for(let I=0;I<S;I++){let A=v[w+I*F+M],k=T[w+I*F+M];if(I===0||M===0){d[I]=A,u[I]=k;continue}let D=I*M*B,R=a[D],C=o[D];d[I]=A*R-k*C,u[I]=A*C+k*R}if(S===2)y[w+M]=d[0]+d[1],x[w+M]=u[0]+u[1],y[w+M+F]=d[0]-d[1],x[w+M+F]=u[0]-u[1];else if(S===4){let I=d[0]+d[2],A=u[0]+u[2],k=d[0]-d[2],D=u[0]-u[2],R=d[1]+d[3],C=u[1]+u[3],$=d[1]-d[3],L=u[1]-u[3],P=s<0?L:-L,O=s<0?-$:$;y[w+M]=I+R,x[w+M]=A+C,y[w+M+F]=k+P,x[w+M+F]=D+O,y[w+M+2*F]=I-R,x[w+M+2*F]=A-C,y[w+M+3*F]=k-P,x[w+M+3*F]=D-O}else for(let I=0;I<S;I++){let A=0,k=0;for(let D=0;D<S;D++){let R=D*I%S*z,C=a[R],$=o[R];A+=d[D]*C-u[D]*$,k+=d[D]*$+u[D]*C}y[w+M+I*F]=A,x[w+M+I*F]=k}}}return g(0,1,r,0,h,l,0,c,f),[h,l]}function Pe(t,e,n=!1){let r=t.length,i=Float64Array.from(t),s=e?Float64Array.from(e):new Float64Array(r);if((r&r-1)===0)return Kr(i,s,n),[i,s];if(as(r))return Xf(i,s,n);let a=Vf(2*r-1),o=n?1:-1,h=new Float64Array(r),l=new Float64Array(r);for(let g=0;g<r;g++){let p=Math.PI*(g*g%(2*r))/r;h[g]=Math.cos(p),l[g]=o*Math.sin(p)}let c=new Float64Array(a),f=new Float64Array(a),d=new Float64Array(a),u=new Float64Array(a);for(let g=0;g<r;g++)c[g]=i[g]*h[g]-s[g]*l[g],f[g]=i[g]*l[g]+s[g]*h[g];d[0]=h[0],u[0]=-l[0];for(let g=1;g<r;g++)d[g]=d[a-g]=h[g],u[g]=u[a-g]=-l[g];Kr(c,f),Kr(d,u);for(let g=0;g<a;g++){let p=c[g]*d[g]-f[g]*u[g],_=c[g]*u[g]+f[g]*d[g];c[g]=p,f[g]=_}Kr(c,f,!0);for(let g=0;g<r;g++){let p=c[g]/a,_=f[g]/a;i[g]=p*h[g]-_*l[g],s[g]=p*l[g]+_*h[g]}return[i,s]}function ls(t,e=t.length){let n=new Float64Array(e);n.set(t.length>e?t.subarray(0,e):t);let[r,i]=Pe(n,null,!1),s=(e>>1)+1;return[r.slice(0,s),i.slice(0,s)]}function hs(t,e,n){let r=new Float64Array(n),i=new Float64Array(n),s=(n>>1)+1,a=Math.min(s,t.length);for(let h=0;h<a;h++)r[h]=t[h],i[h]=e[h];i[0]=0,n%2===0&&a===s&&(i[s-1]=0);for(let h=1;h<s;h++)(n-h>h||n%2===1)&&n-h!==h&&(r[n-h]=r[h],i[n-h]=-i[h]);let[o]=Pe(r,i,!0);for(let h=0;h<n;h++)o[h]/=n;return o}var Qt={seq:0,b:0,pts:null},$r=12,Qo=3,zn=4,Gf=4/3,se={0:["Funk 3 kHz","Walkie-Talkie / FM / AM \\xFCber Mikrofon und Lautsprecher",8e3,256,32,13,92],1:["Funk schmal","schmale oder alte Funkger\\xE4te, starke Rand-D\\xE4mpfung",8e3,256,32,19,83],2:["Breit 5 kHz","Datenbuchse/9600-Port, Kabel, PC \\u2013 Funk nur mit \\u2265 5 kHz NF-Bandbreite",12e3,384,48,13,152]},Jo=[0,1,2],St=[1,2,4,6,8,10],tl={1:"BPSK",2:"QPSK",4:"16-QAM",6:"64-QAM",8:"256-QAM",10:"1024-QAM"},bt=[[1,2],[2,3],[3,4],[5,6],[1,3]],el=["1/2","2/3","3/4","5/6","1/3"],et=2304,ie=256,ps=64,cs=1,ws=1,xs=2;var qe=4,Zr=5,Hr=6,Ze=7,Wf={1:[1.5,1.5,1.5,1.5,1.5],2:[1.6,1.6,1.6,1.6,1.6],4:[1.7,1.8,1.9,2.1,1.7],6:[2.1,2.3,2.4,2.5,2.1],8:[2.4,2.6,2.8,3,2.4],10:[2.6,3,3.2,3.4,2.6]},Qf={1:2.2,2:2.4,4:2.8,6:3.2,8:3.6,10:3.6},Jf=(t,e,n="leistung")=>n==="sauber"?Qf[t]:Wf[t][e],Rn=.89,nl=524288,ht=class extends Error{},gs=class extends ht{},rl=(t,e)=>(t%e+e)%e;function _s(t,e){let n=rl(Qo*(e%zn),$r);return n>=t?0:Math.floor((t-1-n)/$r)+1}function ys(t){let[,,e,n,r,i,s]=se[t];return{fs:e,N:n,cp:r,klo:i,khi:s,Nc:s-i+1}}function ke(t,e,n){let{fs:r,N:i,cp:s,Nc:a}=ys(t),[o,h]=bt[n],l=0;for(let c=0;c<zn;c++)l+=a-_s(a,c);return l/zn*e*o/h*r/(i+s)}function In(t,e,n,r){let{Nc:i}=ys(t),[s,a]=bt[n],o=Math.floor(et*s/a),h=8*(r+4),l=Math.max(1,Math.ceil(h/o)),c=0,f=0;for(;f<ie;)f+=i-_s(i,c),c++;let d=Math.ceil(l*et/e),u=0;for(f=0;f<d;)f+=i-_s(i,c+u),u++;return{k:o,Lb:h,ncw:l,H:c,nq:d,D:u,S:c+u}}function Mt(t,e,n,r){let{fs:i,N:s,cp:a}=ys(t),o=In(t,e,n,r).S;return(2*a+2*s+o*(s+a)+a+s)/i}var ms=class{constructor(e){let[n,r,i,s,a,o,h]=se[e];Object.assign(this,{pid:e,name:n,desc:r,fs:i,N:s,cp:a,klo:o,khi:h});let l=this.Nc=h-o+1;this.Ns=s+a,this.df=i/s,this.fLo=o*this.df,this.fHi=h*this.df,this.backoff=Math.floor(a/4),this.k=Float64Array.from({length:l},(u,g)=>o+g);let c=N(`Tropfen/OFDM/v1/profile${e}`),f=rt(E(c,N("/lts")),l),d=rt(E(c,N("/pilot")),l);this.ltsR=new Float64Array(l),this.ltsI=new Float64Array(l),this.pilotVal=new Float64Array(l);for(let u=0;u<l;u++){let g=Math.PI/4+Math.PI/2*(f[u]&3);this.ltsR[u]=Math.cos(g),this.ltsI[u]=Math.sin(g),this.pilotVal[u]=(1-2*(d[u]&1))*Gf}this.cosT=new Float64Array(l*s),this.sinT=new Float64Array(l*s);for(let u=0;u<l;u++)for(let g=0;g<s;g++){let p=2*Math.PI*(this.k[u]*g%s)/s;this.cosT[u*s+g]=Math.cos(p),this.sinT[u*s+g]=Math.sin(p)}this.ltsTime=this.ifft(this.ltsR,this.ltsI),this.symRate=i/this.Ns,this.pmasks=[0,1,2,3].map(u=>Uint8Array.from({length:l},(g,p)=>rl(p-Qo*(u%zn),$r)===0?1:0))}pilotMask(e){return this.pmasks[e%zn]}ifft(e,n){let{N:r,Nc:i}=this,s=new Float64Array(r),a=2/Math.sqrt(2*i);for(let o=0;o<i;o++){let h=e[o],l=n[o];if(!h&&!l)continue;let c=o*r;for(let f=0;f<r;f++)s[f]+=h*this.cosT[c+f]-l*this.sinT[c+f]}for(let o=0;o<r;o++)s[o]*=a;return s}fft(e,n,r=0){let{N:i,Nc:s}=this,a=new Float64Array(s),o=new Float64Array(s),h=Math.sqrt(2*s)/i,l=new Float64Array(i);for(let c=0;c<i;c++){let f=n+c;l[c]=f>=0&&f<e.length?e[f]:0}for(let c=0;c<s;c++){let f=0,d=0,u=c*i;for(let g=0;g<i;g++)f+=l[g]*this.cosT[u+g],d-=l[g]*this.sinT[u+g];if(f*=h,d*=h,r){let g=2*Math.PI*this.k[c]*r/i,p=Math.cos(g),_=Math.sin(g);a[c]=f*p-d*_,o[c]=f*_+d*p}else a[c]=f,o[c]=d}return[a,o]}},fs=new Map;function It(t){return fs.has(t)||fs.set(t,new ms(t)),fs.get(t)}function Yr(t,e,n){if(e===n)return Float64Array.from(t);let r=tu(e,n),i=n/r,s=e/r,a=t.length,o=os(Math.ceil(a/s))*s,[h,l]=ls(t,o),c=o/s*i,f=Math.floor(c/2)+1,d=new Float64Array(f),u=new Float64Array(f),g=Math.min(h.length,f)-(i<s?1:0);for(let y=0;y<g;y++)d[y]=h[y],u[y]=l[y];let p=hs(d,u,c),_=c/o,m=Math.round(a*i/s),b=new Float64Array(m);for(let y=0;y<m;y++)b[y]=p[y]*_;return b}function tu(t,e){for(;e;){let n=t%e;t=e,e=n}return t}function vs(t,e,n,r,i=100){let s=t.length;if(!s)return new Float64Array(0);let a=os(s),[o,h]=ls(t,a);for(let l=0;l<o.length;l++){let c=l*e/a,f=1;c<n?f=.5*(1+Math.cos(Math.PI*Math.min(1,Math.max(0,(n-c)/i)))):c>r&&(f=.5*(1+Math.cos(Math.PI*Math.min(1,Math.max(0,(c-r)/i))))),o[l]*=f,h[l]*=f}return hs(o,h,a).slice(0,s)}function ks(t,e){let n=new Uint8Array(e);for(let r=0;r<e;r++)n[r]=t[r>>3]>>7-(r&7)&1;return n}function Wt(t,e){return ks(rt(E(N("Tropfen/OFDM/prbs|"),t),e+7>>3),e)}var Yo=null,Ss=()=>Yo||(Yo=Wt(N("hdr-scr"),ie)),Ke=new Map;function il(t,e){let n=String.fromCharCode(...t)+"|"+e;if(Ke.has(n))return Ke.get(n);let r=rt(E(N("Tropfen/OFDM/il|"),t),8*e),i=new DataView(r.buffer,r.byteOffset,r.byteLength),s=new Uint32Array(e),a=new Uint32Array(e);for(let l=0;l<e;l++)s[l]=i.getUint32(8*l),a[l]=i.getUint32(8*l+4);let o=Array.from({length:e},(l,c)=>c).sort((l,c)=>s[l]-s[c]||a[l]-a[c]||l-c),h=Int32Array.from(o);return Ke.size>16&&Ke.delete(Ke.keys().next().value),Ke.set(n,h),h}var sl=(t,e,n,r)=>N(`${t}|${e}|${n}|${r}`),us=new Map;function al(t){if(us.has(t))return us.get(t);let e;if(t===1)e={lv:[1,-1],pat:[[0],[1]],h:1};else{let n=t/2,r=1<<n,i=Math.sqrt(2*(r*r-1)/3),s=[],a=[],o=new Int32Array(r);for(let h=0;h<r;h++){s.push((2*h-(r-1))/i);let l=h^h>>1;a.push(Array.from({length:n},(c,f)=>l>>n-1-f&1)),o[l]=h}e={lv:s,pat:a,h:n,lut:o}}return us.set(t,e),e}function jr(t,e){let{lv:n,h:r,lut:i}=al(e),s=t.length/e,a=new Float64Array(s),o=new Float64Array(s);for(let h=0;h<s;h++){if(e===1){a[h]=t[h]?-1:1;continue}let l=0;for(let f=0;f<r;f++)l=l<<1|t[h*e+f];let c=0;for(let f=0;f<r;f++)c=c<<1|t[h*e+r+f];a[h]=n[i[l]],o[h]=n[i[c]]}return[a,o]}function ol(t,e,n,r,i=t.length){let{lv:s,pat:a,h:o}=al(r),h=new Float64Array(i*r),l=new Float64Array(s.length),c=(f,d,u)=>{for(let g=0;g<s.length;g++){let p=f-s[g];l[g]=p*p}for(let g=0;g<o;g++){let p=1/0,_=1/0;for(let m=0;m<s.length;m++)a[m][g]?l[m]<p&&(p=l[m]):l[m]<_&&(_=l[m]);h[d+g]=(p-_)*u}};for(let f=0;f<i;f++){let d=1/Math.max(n[f],1e-12);c(t[f],f*r,d),r>1&&c(e[f],f*r+o,d)}return h}function ll(t,e=65535){for(let n of t){e^=n<<8;for(let r=0;r<8;r++)e=e&32768?(e<<1^4129)&65535:e<<1&65535}return e}var eu=(()=>{let t=new Uint32Array(256);for(let e=0;e<256;e++){let n=e;for(let r=0;r<8;r++)n=n&1?3988292384^n>>>1:n>>>1;t[e]=n>>>0}return t})();function hl(t){let e=4294967295;for(let n of t)e=eu[(e^n)&255]^e>>>8;return(e^4294967295)>>>0}function nu(t,e,n,r,i,s=0){let a=n<4?1n:2n,o=n<4?n:n-4,h=a<<44n|BigInt(t)<<41n|BigInt(e)<<38n|BigInt(o)<<36n|BigInt(r)<<33n|BigInt(i)<<9n|BigInt(s&511),l=new Uint8Array(8);for(let f=0;f<6;f++)l[f]=Number(h>>BigInt(8*(5-f))&0xFFn);let c=ll(l.subarray(0,6));return l[6]=c>>8,l[7]=c&255,ks(l,64)}function ru(t){let e=new Uint8Array(8);for(let c=0;c<64;c++)e[c>>3]|=t[c]<<7-(c&7);if(ll(e.subarray(0,6))!==(e[6]<<8|e[7]))return null;let n=0n;for(let c=0;c<6;c++)n=n<<8n|BigInt(e[c]);let r=Number(n>>44n),i=Number(n>>41n&7n),s=Number(n>>38n&7n),a=Number(n>>36n&3n),o=Number(n>>33n&7n),h=Number(n>>9n&0xFFFFFFn),l=Number(n&0x1FFn);if(r!==cs&&r!==cs+1||!(i in se)||s>=St.length||o<1||o>7)return null;if(r===cs+1){if(a!==0)return null;a=4}return{pid:i,mi:s,b:St[s],ri:a,ptype:o,length:h,tidx:l}}function Vr(t,e,n,r,i,s=0){let a=In(t.pid,r,i,e.length),o=sl(t.pid,r,i,a.ncw),h=Dn(ie,ps,5).encode(nu(t.pid,St.indexOf(r),i,n,e.length,s)),l=Ss();h=h.map((M,I)=>M^l[I]);let c=hl(e),f=E(e,Uint8Array.of(c>>>24,c>>>16&255,c>>>8&255,c&255)),d=ks(f,f.length*8),u=Dn(et,a.k),g=a.ncw*et,p=new Uint8Array(g);for(let M=0;M<a.ncw;M++){let I=new Uint8Array(a.k);I.set(d.subarray(M*a.k,Math.min(d.length,(M+1)*a.k))),p.set(u.encode(I),M*et)}let _=il(o,g),m=Wt(E(o,N("/scr")),g),b=new Uint8Array(a.nq*r);for(let M=0;M<g;M++)b[M]=p[_[M]]^m[M];b.set(Wt(E(o,N("/pad")),a.nq*r-g),g);let[y,x]=jr(b,r),{S:w,H:v}=a,T=t.Nc,S=Array.from({length:w},()=>new Float64Array(T)),F=Array.from({length:w},()=>new Float64Array(T)),B=0,z=0;for(let M=0;M<w;M++){let I=t.pilotMask(M),A=[];for(let k=0;k<T;k++)I[k]?S[M][k]=t.pilotVal[k]:A.push(k);if(M<v){let k=Math.min(A.length,ie-B),D=Wt(E(o,N("/hfill"),Uint8Array.of(M)),A.length-k);for(let R=0;R<A.length;R++)S[M][A[R]]=1-2*(R<k?h[B+R]:D[R-k]);B+=k}else{let k=Math.min(A.length,a.nq-z),D=null,R=null;k<A.length&&([D,R]=jr(Wt(E(o,N("/tail")),(A.length-k)*r),r));for(let C=0;C<A.length;C++)C<k?(S[M][A[C]]=y[z+C],F[M][A[C]]=x[z+C]):(S[M][A[C]]=D[C-k],F[M][A[C]]=R[C-k]);z+=k}}return{Xr:S,Xi:F,dims:a,tag:o}}function Ms(t,e,n,r){let{N:i,cp:s}=t,a=t.ltsTime,o=e.length,h=new Float64Array(2*s+2*i+o*(i+s)+s+i),l=0;h.set(a.subarray(i-2*s),l),l+=2*s,h.set(a,l),l+=i,h.set(a,l),l+=i;for(let d=0;d<o;d++){let u=t.ifft(e[d],n[d]);h.set(u.subarray(i-s),l),l+=s,h.set(u,l),l+=i}h.set(a.subarray(i-s),l),l+=s,h.set(a,l);let c=0;for(let d of h)c+=d*d;let f=r*Math.sqrt(c/h.length);for(let d=0;d<3;d++){for(let u=0;u<h.length;u++)h[u]=h[u]>f?f:h[u]<-f?-f:h[u];h=vs(h,t.fs,t.fLo-60,t.fHi+60)}return h}function On(t,e,n,r){let i=Math.round(r*t),s=new Float64Array(i),a=Math.min(i,Math.floor(.02*t));for(let o=0;o<i;o++)s[o]=Math.SQRT2*n*Math.sin(2*Math.PI*e*o/t);for(let o=0;o<a;o++)s[o]*=.5*(1-Math.cos(Math.PI*o/a));return s}function Cn(t,e,n,r,i=48e3,s=.5,a=0,o=null,h="leistung"){if(!t.length)throw new Error("OFDM: keine Rahmen.");if(!St.includes(n)||!(r>=0&&r<bt.length)||!(e in se))throw new Error("OFDM: unbekanntes Profil, Modulation oder Coderate.");let l=It(e);if(i<l.fs)throw new Error(`OFDM: Profil P${e} braucht mindestens sr = ${l.fs}.`);let c=t.map(x=>{let{Xr:w,Xi:v}=Vr(l,x[0],x[1],n,r,x[2]||0);return Ms(l,w,v,o??Jf(n,r,h))}),f=0;for(let x of c[0])f+=x*x;let d=[On(l.fs,Math.floor((l.klo+l.khi)/2)*l.df,Math.sqrt(f/c[0].length),s),...c,new Float64Array(Math.floor(.03*l.fs))],u=0;for(let x of d)u+=x.length;let g=new Float64Array(u),p=0;for(let x of d)g.set(x,p),p+=x.length;g=Yr(vs(g,l.fs,l.fLo-60,l.fHi+60),l.fs,i);let _=Math.floor(.05*i),m=new Float64Array(g.length+2*_);m.set(g,_);let b=0;for(let x of m)b=Math.max(b,Math.abs(x));let y=Rn*10**(a/20)/(b||1);for(let x=0;x<m.length;x++)m[x]*=y;return m}var cl=(t,e,n,r,i,s=48e3,a=.5,o=0,h=null,l=0,c="leistung")=>Cn([[t,e,l]],n,r,i,s,a,o,h,c);function iu(t,e){let n=e.length,r=t.length;if(r<n+1)return new Float64Array(1);let i=1;for(;i<r+n;)i<<=1;let s=new Float64Array(i),a=new Float64Array(i),o=new Float64Array(i),h=new Float64Array(i);s.set(t),o.set(e);let[l,c]=Pe(s,a),[f,d]=Pe(o,h);for(let b=0;b<i;b++){let y=l[b]*f[b]+c[b]*d[b],x=c[b]*f[b]-l[b]*d[b];l[b]=y,c[b]=x}let[u]=Pe(l,c,!0),g=0;for(let b of e)g+=b*b;let p=r-n+1,_=new Float64Array(p),m=new Float64Array(r+1);for(let b=0;b<r;b++)m[b+1]=m[b]+t[b]*t[b];for(let b=0;b<p;b++)_[b]=u[b]/i/Math.sqrt(Math.max(m[b+n]-m[b],1e-20)*g);return _}function su(t,e,n=.35,r=64){let i=iu(t,e.ltsTime),s=e.N;if(i.length<=s)return{found:[],nc:i};let a=i.length-s,o=[],h=null,l=-1e9;for(let c=0;c<a;c++){let f=i[c],d=i[c+s],u=Math.sign(f)===Math.sign(d)?Math.min(Math.abs(f),Math.abs(d)):0;u>=n&&(h&&c-l<=2*s?u>h.met&&(h.met=u,h.i=c):(h={met:u,i:c},o.push(h)),l=c)}return o.sort((c,f)=>f.met-c.met),{found:o.slice(0,r).map(c=>[c.met,c.i]),nc:i}}function Ln(t,e){if(e>0&&e<t.length-1){let n=Math.abs(t[e-1]),r=Math.abs(t[e]),i=Math.abs(t[e+1]),s=n-2*r+i;if(s!==0)return e+.5*(n-i)/s}return e}function fl(t){let e=1,n=1;for(let r=1;r<60&&(n*=(t/(2*r))**2,e+=n,!(n<1e-17*e));r++);return e}var au=fl(8);function Vo(t,e,n,r,i=48){let s=i/2,a=new Float64Array(r),o=t.length;for(let h=0;h<r;h++){let l=e+h*n,c=Math.floor(l),f=l-c,d=0;for(let u=-s+1;u<=s;u++){let g=c+u;if(g<0||g>=o)continue;let p=u-f,_=1-(p/(s+.5))**2;if(_<=0)continue;let m=fl(8*Math.sqrt(Math.min(1,_)))/au,b=p===0?1:Math.sin(Math.PI*p)/(Math.PI*p);d+=t[g]*b*m}a[h]=d}return a}var $e=(t,e,n,r)=>[t*n-e*r,t*r+e*n],Xr=(t,e)=>Math.atan2(e,t);function ou(t,e,n,r,i){let s=e.N,a=e.backoff,o=Math.round(n)-a,h=Math.round(r)-a;if(o<0||h+s>t.length)return(r-n)/i;let[l,c]=e.fft(t,h),[f,d]=e.fft(t,o),u=new Float64Array(e.Nc),g=new Float64Array(e.Nc);for(let y=0;y<e.Nc;y++)u[y]=l[y]*f[y]+c[y]*d[y],g[y]=c[y]*f[y]-l[y]*d[y];let p=0,_=0;for(let y=1;y<e.Nc;y++)p+=u[y]*u[y-1]+g[y]*g[y-1],_+=g[y]*u[y-1]-u[y]*g[y-1];let m=-Xr(p,_)*s/(2*Math.PI),b=h-o+m;return Math.abs(b-(r-n))>2?(r-n)/i:b/i}function ul(t){let e=Float64Array.from(t);for(let n=1;n<e.length;n++){let r=e[n]-e[n-1];r=r-2*Math.PI*Math.round(r/(2*Math.PI)),e[n]=e[n-1]+r}return e}function je(t,e,n){let r=Math.floor(n);return e.fft(t,r,n-r)}function Xo(t,e,n,r){let i=e.N,s=e.backoff,a=v=>Math.floor(v)>=0&&Math.floor(v)+i<=t.length;if(!a(n-s)||!a(n+i-s))return null;let[o,h]=je(t,e,n-s),[l,c]=je(t,e,n+i-s),f=new Float64Array(e.Nc),d=new Float64Array(e.Nc);for(let v=0;v<e.Nc;v++){let T=(o[v]+l[v])/2,S=(h[v]+c[v])/2,F=e.ltsR[v],B=e.ltsI[v];f[v]=T*F+S*B,d[v]=S*F-T*B}let u=[],g=[];for(let v=0;v<r;v++){let T=n+2*i+v*e.Ns+e.cp-s;if(!a(T))break;let[S,F]=je(t,e,T),B=e.pilotMask(v),z=[],M=[];for(let k=0;k<e.Nc;k++)if(B[k]){let D=f[k]*e.pilotVal[k],R=d[k]*e.pilotVal[k],C=D*D+R*R||1e-30;z.push([(S[k]*D+F[k]*R)/C,(F[k]*D-S[k]*R)/C]),M.push(f[k]*f[k]+d[k]*d[k])}let I=0,A=0;for(let k=1;k<z.length;k++){let D=Math.sqrt(M[k]*M[k-1]);I+=(z[k][0]*z[k-1][0]+z[k][1]*z[k-1][1])*D,A+=(z[k][1]*z[k-1][0]-z[k][0]*z[k-1][1])*D}u.push(Xr(I,A)),g.push(Math.hypot(I,A))}if(u.length<8)return null;let p=Array.from(ul(u),v=>-v*i/(2*Math.PI*$r)),_=0,m=0,b=0,y=0,x=0;for(let v=0;v<p.length;v++){let T=v*e.Ns,S=g[v]+1e-12;_+=S,m+=S*T,b+=S*T*T,y+=S*p[v],x+=S*T*p[v]}let w=(_*x-m*y)/(_*b-m*m);return!Number.isFinite(w)||Math.abs(w)>6e-4?null:1+w}function Go(t,e,n=9,r=null){let i=t.length;r=r||new Float64Array(i).fill(1);let s=0,a=0;for(let u=1;u<i;u++){let g=Math.sqrt(r[u]*r[u-1]);s+=(t[u]*t[u-1]+e[u]*e[u-1])*g,a+=(e[u]*t[u-1]-t[u]*e[u-1])*g}let o=Xr(s,a),h=new Float64Array(i),l=new Float64Array(i);for(let u=0;u<i;u++){let g=Math.cos(o*u),p=Math.sin(o*u);h[u]=t[u]*g+e[u]*p,l[u]=e[u]*g-t[u]*p}let c=new Float64Array(i),f=new Float64Array(i),d=n>>1;for(let u=0;u<i;u++){let g=Math.max(0,u-d),p=Math.min(i,u+d+1),_,m;if(p-g>=5){let x=[[0,0,0],[0,0,0],[0,0,0]],w=[0,0,0],v=[0,0,0];for(let T=g;T<p;T++){let S=T-u,F=r[T],B=[1,S,S*S];for(let z=0;z<3;z++){w[z]+=F*B[z]*h[T],v[z]+=F*B[z]*l[T];for(let M=0;M<3;M++)x[z][M]+=F*B[z]*B[M]}}_=Wo(x,w),m=Wo(x,v)}else{let x=0;_=0,m=0;for(let w=g;w<p;w++)x+=r[w],_+=r[w]*h[w],m+=r[w]*l[w];_/=x||1,m/=x||1}let b=Math.cos(o*u),y=Math.sin(o*u);c[u]=_*b-m*y,f[u]=_*y+m*b}return[c,f]}function Wo(t,e){let n=s=>s[0][0]*(s[1][1]*s[2][2]-s[1][2]*s[2][1])-s[0][1]*(s[1][0]*s[2][2]-s[1][2]*s[2][0])+s[0][2]*(s[1][0]*s[2][1]-s[1][1]*s[2][0]),r=n(t);if(Math.abs(r)<1e-18)return e[0]/(t[0][0]||1);let i=[[e[0],t[0][1],t[0][2]],[e[1],t[1][1],t[1][2]],[e[2],t[2][1],t[2][2]]];return n(i)/r}function ds(t,e=9){let n=t.length;if(e<=1||n<3)return Float64Array.from(t);let r=e>>1,i=new Float64Array(n);for(let s=0;s<n;s++){let a=Math.max(0,s-r),o=Math.min(n,s+r+1),h=0,l=0,c=0,f=0,d=0;for(let p=a;p<o;p++)h++,l+=p,c+=p*p,f+=t[p],d+=p*t[p];let u=h*c-l*l,g=u>1e-9?(h*d-l*f)/u:0;i[s]=(f-g*l)/h+g*s}return i}var qr=class{constructor(e,n,r,i,s=4){this.P=n,this.span=s,this.S=i;let a=n.N,o=n.backoff,h=n.Nc;[this.L1r,this.L1i]=je(e,n,r-o),[this.L2r,this.L2i]=je(e,n,r+a-o),this.Yr=[],this.Yi=[];for(let l=0;l<i;l++){let[c,f]=je(e,n,r+2*a+l*n.Ns+n.cp-o);this.Yr.push(c),this.Yi.push(f)}this.refR=Array.from({length:i},()=>new Float64Array(h)),this.refI=Array.from({length:i},()=>new Float64Array(h)),this.rel=Array.from({length:i},()=>new Uint8Array(h));for(let l=0;l<i;l++){let c=n.pilotMask(l);for(let f=0;f<h;f++)c[f]&&(this.refR[l][f]=n.pilotVal[f],this.rel[l][f]=1)}this.estimate()}estimate(e=3){let n=this.P,r=n.N,i=n.Nc,s=this.S,a=n.k,o=new Float64Array(i),h=new Float64Array(i);for(let A=0;A<i;A++){let k=this.L1r[A]+this.L2r[A],D=this.L1i[A]+this.L2i[A],R=n.ltsR[A],C=n.ltsI[A];o[A]=k*R+D*C,h[A]=D*R-k*C}let[l,c]=Go(o.map(A=>A/2),h.map(A=>A/2)),f=Math.round(this.span*20)+1,d=Float64Array.from({length:f},(A,k)=>-this.span+2*this.span*k/(f-1)),u=0;for(let A of this.rel)for(let k of A)u+=k;let g=u/(s*i)>.5,p=g?3:9,_=new Float64Array(s),m=new Float64Array(s),b=new Float64Array(s),y=Array.from({length:s},()=>new Float64Array(i)),x=Array.from({length:s},()=>new Float64Array(i)),w=new Float64Array(i*f),v=new Float64Array(i*f);for(let A=0;A<i;A++)for(let k=0;k<f;k++){let D=-2*Math.PI*a[A]*d[k]/r;w[A*f+k]=Math.cos(D),v[A*f+k]=Math.sin(D)}for(let A=0;A<e;A++){let k=new Float64Array(s),D=new Float64Array(s);for(let O=0;O<s;O++){let q=this.rel[O],G=this.Yr[O],X=this.Yi[O],_t=this.refR[O],Xt=this.refI[O],Nt=new Float64Array(i),me=new Float64Array(i),Ja=0;for(let H=0;H<i;H++){if(!q[H])continue;let[Bt,Ut]=$e(l[H],c[H],_t[H],Xt[H]),at=Bt*Bt+Ut*Ut;at&&(Nt[H]=G[H]*Bt+X[H]*Ut,me[H]=X[H]*Bt-G[H]*Ut,Ja+=at)}let to=0,eo=-1,Oe=new Float64Array(f);for(let H=0;H<f;H++){let Bt=0,Ut=0;for(let at=0;at<i;at++){if(!Nt[at]&&!me[at])continue;let lo=w[at*f+H],ho=v[at*f+H];Bt+=Nt[at]*lo-me[at]*ho,Ut+=Nt[at]*ho+me[at]*lo}Oe[H]=Math.hypot(Bt,Ut),Oe[H]>eo&&(eo=Oe[H],to=H)}let Mr=Math.min(f-2,Math.max(1,to)),no=Oe[Mr-1],ff=Oe[Mr],ro=Oe[Mr+1],io=no-2*ff+ro,uf=io!==0?.5*(no-ro)/io:0;b[O]=d[Mr]+uf*(d[1]-d[0]);let so=0,ao=0;for(let H=0;H<i;H++){if(!Nt[H]&&!me[H])continue;let Bt=-2*Math.PI*a[H]*b[O]/r,Ut=Math.cos(Bt),at=Math.sin(Bt);so+=Nt[H]*Ut-me[H]*at,ao+=Nt[H]*at+me[H]*Ut}let oo=Math.max(Ja,1e-12);_[O]=so/oo,m[O]=ao/oo,D[O]=Math.hypot(_[O],m[O]),k[O]=Xr(_[O],m[O])}let R=ds(D,p),C=ds(ul(k),p);b=ds(b,p);for(let O=0;O<s;O++){let q=R[O]*Math.cos(C[O]),G=R[O]*Math.sin(C[O]);Math.hypot(q,G)<=1e-6&&(q=1e-6,G=0),_[O]=q,m[O]=G;for(let X=0;X<i;X++){let _t=2*Math.PI*a[X]*b[O]/r;[y[O][X],x[O][X]]=$e(q,G,Math.cos(_t),Math.sin(_t))}}let $=Float64Array.from(o),L=Float64Array.from(h),P=new Float64Array(i).fill(2);for(let O=0;O<s;O++){let q=this.rel[O];for(let G=0;G<i;G++){if(!q[G])continue;let[X,_t]=$e(y[O][G],x[O][G],this.refR[O][G],this.refI[O][G]),Xt=X*X+_t*_t,Nt=this.refR[O][G]**2+this.refI[O][G]**2;Xt&&($[G]+=Nt*(this.Yr[O][G]*X+this.Yi[O][G]*_t)/Xt,L[G]+=Nt*(this.Yi[O][G]*X-this.Yr[O][G]*_t)/Xt),P[G]+=Nt}}[l,c]=Go($.map((O,q)=>O/P[q]),L.map((O,q)=>O/P[q]),g?3:9,P)}this.Hr=l,this.Hi=c,this.Cr=y,this.Ci=x,this.tau=b;let T=new Float64Array(i),S=new Float64Array(i),F=[];for(let A=0;A<s;A++){let k=new Float64Array(i);for(let D=0;D<i;D++){if(!this.rel[A][D])continue;let[R,C]=$e(l[D],c[D],y[A][D],x[A][D]),[$,L]=$e(R,C,this.refR[A][D],this.refI[A][D]),P=(this.Yr[A][D]-$)**2+(this.Yi[A][D]-L)**2;k[D]=P,T[D]+=P,S[D]++}F.push(k)}let B=new Float64Array(i);for(let A=0;A<i;A++)B[A]=(T[A]+((this.L1r[A]-this.L2r[A])**2+(this.L1i[A]-this.L2i[A])**2)/2)/(S[A]+1);let z=new Float64Array(i+6);for(let A=0;A<i+6;A++)z[A]=B[Math.min(i-1,Math.max(0,A-3))];let M=0;for(let A=0;A<i;A++)M+=l[A]**2+c[A]**2;M/=i;let I=new Float64Array(i);for(let A=0;A<i;A++){let k=0;for(let D=0;D<7;D++)k+=z[A+D];I[A]=Math.max(k/7,1e-9*M)}this.sig2=I,this.eta=new Float64Array(s);for(let A=0;A<s;A++){let k=0,D=0;for(let R=0;R<i;R++)this.rel[A][R]&&(k++,D+=F[A][R]/I[R]);this.eta[A]=Math.max(1,k>0?D/k:1)}}equalize(e){let n=[],r=[],i=[];for(let s=0;s<this.S;s++)for(let a=0;a<this.P.Nc;a++){if(!e[s][a])continue;let[o,h]=$e(this.Hr[a],this.Hi[a],this.Cr[s][a],this.Ci[s][a]),l=o*o+h*h;Math.sqrt(l)<=1e-12&&(o=1e-12,h=0,l=1e-24),n.push((this.Yr[s][a]*o+this.Yi[s][a]*h)/l),r.push((this.Yi[s][a]*o-this.Yr[s][a]*h)/l),i.push(this.sig2[a]*this.eta[s]/l)}return{xr:Float64Array.from(n),xi:Float64Array.from(r),v:Float64Array.from(i)}}snrDb(){return Array.from(this.sig2,(e,n)=>10*Math.log10((this.Hr[n]**2+this.Hi[n]**2)/e))}};function Gr(t,e,n=0){return Array.from({length:e},(r,i)=>{let s=new Uint8Array(t.Nc);if(i>=n){let a=t.pilotMask(i);for(let o=0;o<t.Nc;o++)s[o]=a[o]?0:1}return s})}var bs=t=>Number.isNaN(t)?0:t>30?30:t<-30?-30:t;function Wr(t,e,n){let r=In(e.pid,1,0,0).H,i=new qr(t,e,n,r),{xr:s,xi:a,v:o}=i.equalize(Gr(e,r)),h=ol(s,a,o,1).subarray(0,ie),l=Ss();for(let d=0;d<ie;d++)h[d]=bs(h[d])*(1-2*l[d]);let c=Dn(ie,ps,5).decode(h);if(!c.ok)return null;let f=ru(c.hard.subarray(0,ps));return!f||f.pid!==e.pid?null:(f.cw=c.hard,f)}function As(t,e,n,r,i){let s=e.N,a=n+2*s+i*e.Ns+e.cp,o=a-n,h=Math.floor(5e-4*o)+6,l=Math.floor(a)-h,c=Math.floor(a)+h,f=1;if(l>=0&&c<r.length){let g=0,p=-1;for(let _=l;_<=c;_++)Math.abs(r[_])>p&&(p=Math.abs(r[_]),g=_);p>.25&&(f=ou(t,e,n,Ln(r,g),o),Math.abs(f-1)>6e-4&&(f=1))}let d=4*s,u=Math.ceil(a+s+2*d-n)+s;if(f===1&&i>=8){let g=Xo(t,e,n,i);if(g!==null&&Math.abs(g-1)>2e-6){let p=Xo(Vo(t,n-d*g,g,u),e,d,i);f=g*(p!==null&&Math.abs(p-1)<5e-5?p:1)}}return Math.abs(f-1)>1e-6?{y:Vo(t,n-d*f,f,u),t0:d,rho:f}:{y:t,t0:n,rho:f}}function Ts(t,e,n,r){let i=0;for(let s=0;s<r;s++)n+2*e.N+s*e.Ns+e.cp-e.backoff+e.N>t.length+.5&&i++;return{n:i,secs:Math.max(0,(n+2*e.N+r*e.Ns-t.length)/e.fs)}}var lu=t=>`Die Aufnahme endet mitten im Rahmen (es fehlen \\u2248 ${Math.max(t,.05).toFixed(1)} s)`;function Es(t,e,n,r,i,s){let a=i.H,o=new qr(t,e,n,i.S),h=Ss(),l=0;for(let c=0;c<a;c++){let f=e.pilotMask(c),d=[];for(let p=0;p<e.Nc;p++)f[p]||d.push(p);let u=Math.min(d.length,ie-l),g=Wt(E(s,N("/hfill"),Uint8Array.of(c)),d.length-u);for(let p=0;p<d.length;p++)o.refR[c][d[p]]=1-2*(p<u?r.cw[l+p]^h[l+p]:g[p-u]),o.refI[c][d[p]]=0,o.rel[c][d[p]]=1;l+=u}return o.estimate(),o}function Fs(t,e,n,r,i){let{b:s,ri:a}=n,{k:o,ncw:h,H:l,S:c}=r,f=Dn(et,o),d=h*et,u=il(i,d),g=Wt(E(i,N("/scr")),d),p=Wt(E(i,N("/pad")),r.nq*s-d),_=Gr(e,c,l),m=0;for(let v of _)for(let T of v)m+=T;let b=m-r.nq,[y,x]=b?jr(Wt(E(i,N("/tail")),b*s),s):[new Float64Array(0),new Float64Array(0)],w=0;for(let v=0;v<3;v++){let{xr:T,xi:S,v:F}=t.equalize(_);if(v===0){let L=Math.min(400,r.nq),P=Math.max(1,Math.floor(r.nq/L)),O=new Float32Array(2*L);for(let q=0;q<L;q++)O[2*q]=T[q*P],O[2*q+1]=S[q*P];Qt.seq++,Qt.b=s,Qt.pts=O}let B=ol(T,S,F,s,r.nq),z=new Float64Array(d);for(let L=0;L<d;L++)z[u[L]]=bs(B[L])*(1-2*g[L]);let M=new Uint8Array(d),I=new Float64Array(d),A=!0;w=0;for(let L=0;L<h;L++){let P=z.subarray(L*et,(L+1)*et);for(let q=0;q<o;q++)L*o+q>=r.Lb&&(P[q]=30);for(let q=0;q<et;q++)P[q]=bs(P[q]);let O=f.decode(P);M.set(O.hard,L*et),I.set(O.post,L*et),O.ok?w++:A=!1}if(A){let L=new Uint8Array(r.Lb);for(let X=0,_t=0;X<h&&_t<r.Lb;X++)for(let Xt=0;Xt<o&&_t<r.Lb;Xt++)L[_t++]=M[X*et+Xt];let P=new Uint8Array(r.Lb/8);for(let X=0;X<r.Lb;X++)P[X>>3]|=L[X]<<7-(X&7);let O=P.slice(0,-4),q=hl(O);if((P[P.length-4]<<24|P[P.length-3]<<16|P[P.length-2]<<8|P[P.length-1])>>>0!==q)throw new ht("CRC-32 der Nutzdaten falsch");let G=0;for(let X=0;X<d;X++)z[X]<0!=(M[X]===1)&&G++;return{data:O,passes:v+1,corrected:G}}let k=new Uint8Array(r.nq*s),D=new Uint8Array(r.nq);for(let L=0;L<d;L++){let P=u[L];k[L]=(I[P]<0?1:0)^g[L]}k.set(p,d);for(let L=0;L<r.nq;L++){let P=1;for(let O=0;O<s;O++){let q=L*s+O;if(q<d&&!(Math.abs(I[u[q]])>6)){P=0;break}}D[L]=P}let[R,C]=jr(k,s),$=0;for(let L=0;L<c;L++)for(let P=0;P<e.Nc;P++)_[L][P]&&($<r.nq?(t.refR[L][P]=R[$],t.refI[L][P]=C[$],t.rel[L][P]=D[$]):(t.refR[L][P]=y[$-r.nq],t.refI[L][P]=x[$-r.nq],t.rel[L][P]=1),$++);t.estimate()}throw new ht(`LDPC: ${h-w} von ${h} Codew\\xF6rtern nicht korrigierbar \\u2013 Signal zu schwach/gest\\xF6rt`)}function Qr(t,e){let n=0;for(let s of t)n+=s;n=t.length?n/t.length:0;let r=Float64Array.from(t,s=>s-n),i=new Map;for(let s of Jo){let a=It(s);e<2*(a.fHi+100)||i.has(a.fs)||i.set(a.fs,vs(Yr(r,e,a.fs),a.fs,150,a.fs/2-150,80))}return i}function Jr(t,e=4e3,n=.35){let r=[];for(let i of Jo){let s=It(i);if(!t.has(s.fs))continue;let{found:a,nc:o}=su(t.get(s.fs),s,n,e);for(let[h,l]of a)r.push({t:l/s.fs,met:h,pid:i,i:l,nc:o})}return r.sort((i,s)=>i.t-s.t||s.met-i.met),r}function hu(t,e,n){let r=Qr(t,e),i=Jr(r),s=[],a=[],o=[];for(let h of i){if(o.some(([m,b])=>m-.01<=h.t&&h.t<b))continue;let l=It(h.pid),c=r.get(l.fs),f=Ln(h.nc,h.i),d=Wr(c,l,f);if(!d)continue;if(d.length>nl){a.push(new ht("Kopf meldet eine unzul\\xE4ssige L\\xE4nge"));continue}let u=In(h.pid,d.b,d.ri,d.length),g=sl(h.pid,d.b,d.ri,u.ncw),p=h.t+(2*l.N+u.S*l.Ns+l.cp+l.N)/l.fs,_;try{let m=Ts(c,l,f,u.S);if(m.n>Math.max(2,Math.floor(u.D/4)))throw new ht(lu(m.secs));let b=As(c,l,f,h.nc,u.S),y=Es(b.y,l,b.t0,d,u,g),x=Fs(y,l,d,u,g),w=y.snrDb(),v=w.slice().sort((S,F)=>S-F),T=v.length%2?v[v.length>>1]:(v[v.length/2-1]+v[v.length/2])/2;_={payload:x.data,ptype:d.ptype,pid:h.pid,b:d.b,ri:d.ri,tidx:d.tidx,passes:x.passes,corrected:x.corrected,snr_db:T,snr_carriers:w,sco_ppm:(b.rho-1)*1e6,metric:h.met,symbols:u.S,t_start:h.t,t_end:p}}catch(m){if(m instanceof ht){a.push(m);continue}throw m}if(s.push(_),o.push([h.t,p]),n)break}return{frames:s,errs:a}}function dl(t,e){let{frames:n,errs:r}=hu(t,e,!0);if(n.length)return n[0];throw r.length?new ht("OFDM-Rahmen erkannt, aber nicht decodierbar: "+r[r.length-1].message):new gs("Kein OFDM-Rahmen gefunden.")}function pl(t,e){let n=Qr(t,e),r=[];for(let i of Jr(n)){if(r.some(l=>l.t_start-.01<=i.t&&i.t<l.t_end))continue;let s=It(i.pid),a=n.get(s.fs),o=Wr(a,s,Ln(i.nc,i.i));if(!o||o.length>nl)continue;let h=In(i.pid,o.b,o.ri,o.length);r.push({t_start:i.t,t_end:i.t+(2*s.N+h.S*s.Ns+s.cp+s.N)/s.fs,pid:i.pid,hdr:o})}return r}var wr=mn(nn(),1);var da=mn(nn(),1);var n0=[0,-6,-12],J=[...[0,1,2].flatMap(t=>n0.map(e=>[t,e])),[0,0]],r0={0:2,1:2,2:4},i0=3.6,ua=33,nc=8192,ca=new Map;function er(t){return ca.has(t)||ca.set(t,rt(N(`Tropfen/OFDM/Kanaltest/v1|${t}`),r0[t]*(et/2/8)-4)),ca.get(t)}var s0=t=>{let e=0;for(let i of t)e+=i.length;let n=new Float64Array(e),r=0;for(let i of t)n.set(i,r),r+=i.length;return n},a0=t=>{let e=0;for(let n of t)e+=n*n;return Math.sqrt(e/(t.length||1))};function rn(t=48e3,e=.5,n=null,r=null,i=0){let s=[];n&&s.push(_i(n,t)),J.forEach(([f,d],u)=>{if(r&&!r.includes(u))return;let g=It(f),{Xr:p,Xi:_}=Vr(g,er(f),qe,2,0,u),m=Yr(Ms(g,p,_,i0),g.fs,t),b=0;for(let x of m)b=Math.max(b,Math.abs(x));let y=Rn*10**(d/20)/(b||1);s.push(m.map(x=>x*y))});let a=It(0),o=On(t,Math.floor((a.klo+a.khi)/2)*a.df,a0(s[s.length-1]),e),h=new Float64Array(Math.floor(.05*t)),l=s0([h,o,...s,new Float64Array(Math.floor(.03*t)),h]),c=10**(i/20);if(c!==1)for(let f=0;f<l.length;f++)l[f]*=c;return l}var o0=Uint8Array.of(84,67,1),rc=["bericht","ruf","daten","nachschub","ok"];function l0(t){if(!rc.includes(t.typ))throw new Error("Steuerrahmen: unbekannter Typ");let e=da.default.deflate(N(JSON.stringify(t)),{level:9}),n=new Uint8Array(3+e.length);if(n.set(o0),n.set(e,3),n.length>nc)throw new Error("Steuerrahmen zu gro\\xDF");return n}function pa(t,e){let n;try{n=da.default.inflate(t)}catch{throw new Error("unlesbar")}if(!n||n.length>e)throw new Error("zu gro\\xDF");return n}function ic(t){if(t.length>nc||t[0]!==84||t[1]!==67||t[2]!==1)throw new Error("kein Steuerrahmen");let e;try{e=JSON.parse(new TextDecoder("utf-8",{fatal:!0}).decode(pa(t.subarray(3),65536)))}catch{throw new Error("Steuerrahmen unlesbar")}if(!e||typeof e!="object"||Array.isArray(e)||!rc.includes(e.typ))throw new Error("Steuerrahmen: unbekannter Typ");return e}var _i=(t,e,n=0,r=0)=>cl(l0(t),Hr,0,2,0,e,n,r);function sc(t,e){let n=e.best,r=i=>Math.round(i*100)/100;return{typ:"bericht",v:1,margin:e.margin,fluct:r(e.fluct||0),empf:n==null?null:{pid:n.pid,b:n.b,ri:n.ri,level_db:n.level_db,kbps:r(n.kbps),reserve:r(n.reserve),spitze:n.spitze||"leistung"},zeilen:e.rows.map(i=>[i.pid,i.level_db,Math.round(i.snr_db*10)/10,i.b,i.ri,r(i.kbps)])}}function ga(t){let e=t&&t.empf;if(!e||typeof e!="object")return null;let n=i=>typeof i=="number"&&Number.isFinite(i)?i:NaN,r={pid:Math.trunc(n(e.pid)),b:Math.trunc(n(e.b)),ri:Math.trunc(n(e.ri)),level_db:n(e.level_db),kbps:e.kbps==null?0:n(e.kbps),reserve:e.reserve==null?0:n(e.reserve),spitze:e.spitze==="sauber"?"sauber":"leistung"};return[r.pid,r.b,r.ri,r.level_db,r.kbps,r.reserve].some(Number.isNaN)||!(r.pid in se)||!St.includes(r.b)||!(r.ri>=0&&r.ri<bt.length)||!(r.level_db>=-40&&r.level_db<=0)?null:r}function h0(t,e){let n=Array.from({length:5},(a,o)=>t.reduce((h,l)=>h+l**o,0)),r=[0,1,2].map(a=>t.reduce((o,h,l)=>o+h**a*e[l],0)),i=[[n[4],n[3],n[2]],[n[3],n[2],n[1]],[n[2],n[1],n[0]]],s=[r[2],r[1],r[0]];return c0(i,s)}function c0(t,e){let n=t.map((r,i)=>[...r,e[i]]);for(let r=0;r<3;r++){let i=r;for(let s=r+1;s<3;s++)Math.abs(n[s][r])>Math.abs(n[i][r])&&(i=s);if([n[r],n[i]]=[n[i],n[r]],Math.abs(n[r][r])<1e-300)return[0,0,0];for(let s=0;s<3;s++)if(s!==r){let a=n[s][r]/n[r][r];for(let o=r;o<4;o++)n[s][o]-=a*n[r][o]}}return[n[0][3]/n[0][0],n[1][3]/n[1][1],n[2][3]/n[2][2]]}var ec=t=>{let e=Array.from(t).sort((r,i)=>r-i),n=e.length;return n?n%2?e[n>>1]:(e[n/2-1]+e[n/2])/2:NaN},f0=t=>{let e=t.reduce((n,r)=>n+r,0)/t.length;return Math.sqrt(t.reduce((n,r)=>n+(r-e)**2,0)/t.length)};function u0(t,e,n,r,i){let{Xr:s,Xi:a,dims:o,tag:h}=Vr(e,er(e.pid),qe,2,0,i.tidx);if(Ts(t,e,n,o.S).n)throw new ht("Aufnahme abgeschnitten");let l=As(t,e,n,r,o.S),c=Es(l.y,e,l.t0,i,o,h),{H:f,S:d}=o,u=e.Nc,g=Gr(e,d,f),p=(k,D)=>{let R=c.Hr[D],C=c.Hi[D],$=c.Cr[k][D],L=c.Ci[k][D];return[R*$-C*L,R*L+C*$]},_=[],m=new Float64Array(u),b=new Float64Array(u);for(let k=f;k<d;k++){let D=new Float64Array(u).fill(NaN);for(let R=0;R<u;R++){if(!g[k][R])continue;let[C,$]=p(k,R),L=C*s[k][R]-$*a[k][R],P=C*a[k][R]+$*s[k][R],O=(c.Yr[k][R]-L)**2+(c.Yi[k][R]-P)**2;D[R]=O,m[R]+=O,b[R]++}_.push(D)}let y=Array.from(m,(k,D)=>k/b[D]),x=Array.from({length:u+6},(k,D)=>y[Math.min(u-1,Math.max(0,D-3))]),w=0;for(let k=0;k<u;k++)w+=c.Hr[k]**2+c.Hi[k]**2;w/=u,y=y.map((k,D)=>Math.max(x.slice(D,D+7).reduce((R,C)=>R+C,0)/7,1e-12*w));let v=_.map(k=>{let D=0,R=0;for(let C=0;C<u;C++)Number.isNaN(k[C])||(D+=k[C]/y[C],R++);return D/R}),T=v.reduce((k,D)=>k+D,0)/v.length;v=v.map(k=>k/T);let S=[];for(let k=f;k<d;k++){let D=new Float64Array(u);for(let R=0;R<u;R++){let[C,$]=p(k,R);D[R]=(C*C+$*$)/(y[R]*v[k-f])}S.push(D)}if(S.some(k=>k.some(D=>!Number.isFinite(D))))throw new ht("Messung unbrauchbar");let F=S.map(k=>Math.min(10*Math.log10(k.reduce((D,R)=>D+R,0)/u),ua)),B=F.map((k,D)=>F.length>1?-1+2*D/(F.length-1):0),z;if(F.length>=8){let[k,D,R]=h0(B,F);z=B.map(C=>k*C*C+D*C+R)}else z=F.map(()=>ec(F));let M=(Math.max(...z)-Math.min(...z))/2-2*f0(F.map((k,D)=>k-z[D]))*Math.sqrt(3/Math.max(F.length,1)),I=[];for(let k of S)for(let D of k)I.push(D);let A={pid:e.pid,level_db:J[i.tidx][1],tidx:i.tidx,snr:S,snr_db:10*Math.log10(ec(I)),sco_ppm:(l.rho-1)*1e6,clicks:v.filter(k=>k>3).length/v.length,decoded:!0,sym_db:F,dip:Math.max(0,M)};try{Fs(c,e,i,o,h)}catch(k){if(k instanceof ht)A.decoded=!1;else throw k}return A}function ac(t,e){if(!t.length)throw new Error("Aufnahme ist leer.");let n=0;for(let s=1;s<t.length;s++)Math.abs(t[s])>=.98&&t[s]===t[s-1]&&n++;let r=Qr(t,e),i={};for(let s of Jr(r,8,.3)){let a=It(s.pid),o=r.get(a.fs),h=Ln(s.nc,s.i),l=Wr(o,a,h);if(!(!l||l.ptype!==qe||l.tidx>=J.length||J[l.tidx][0]!==s.pid||l.b!==2||l.ri!==0||l.length!==er(s.pid).length||l.tidx in i))try{i[l.tidx]=u0(o,a,h,s.nc,l)}catch(c){if(!(c instanceof ht)&&!(c instanceof RangeError))throw c}}if(!Object.keys(i).length)throw new Error("In der Aufnahme wurde kein Kanaltest-Rahmen gefunden.");return{frames:i,clipped:t.length>1?n/(t.length-1):0,fs:e}}function d0(t){let e=new Float64Array(t),n=new Float64Array(t),r=Array.from({length:t},(s,a)=>Float64Array.from({length:t},(o,h)=>a===h?1:0));for(let s=1;s<t;s++)n[s-1]=Math.sqrt(s/2);for(let s=0;s<t;s++){let a=0,o;do{for(o=s;o<t-1;o++){let h=Math.abs(e[o])+Math.abs(e[o+1]);if(Math.abs(n[o])<=1e-15*h)break}if(o!==s){if(a++>60)break;let h=(e[s+1]-e[s])/(2*n[s]),l=Math.hypot(h,1);h=e[o]-e[s]+n[s]/(h+(h>=0?Math.abs(l):-Math.abs(l)));let c=1,f=1,d=0,u;for(u=o-1;u>=s;u--){let g=c*n[u],p=f*n[u];if(n[u+1]=l=Math.hypot(g,h),l===0){e[u+1]-=d,n[o]=0;break}c=g/l,f=h/l,h=e[u+1]-d,l=(e[u]-h)*c+2*f*p,e[u+1]=h+(d=c*l),h=f*l-p;for(let _=0;_<t;_++)g=r[_][u+1],r[_][u+1]=c*r[_][u]+f*g,r[_][u]=f*r[_][u]-c*g}if(l===0&&u>=s)continue;e[s]-=d,n[s]=h,n[o]=0}}while(o!==s)}let i=Array.from({length:t},(s,a)=>a).sort((s,a)=>e[s]-e[a]);return{x:i.map(s=>e[s]),w:i.map(s=>Math.sqrt(Math.PI)*r[0][s]**2)}}var tr=null,fa=new Map;function p0(t){if(t===1)return{lv:[1,-1],pat:[[0],[1]],h:1};let e=t/2,n=1<<e,r=Math.sqrt(2*(n*n-1)/3),i=[],s=[];for(let a=0;a<n;a++){i.push((2*a-(n-1))/r);let o=a^a>>1;s.push(Array.from({length:e},(h,l)=>o>>e-1-l&1))}return{lv:i,pat:s,h:e}}function oc(t){if(fa.has(t))return fa.get(t);tr=tr||d0(48);let{lv:e,pat:n,h:r}=p0(t),i=241,s=Float64Array.from({length:i},(f,d)=>-10+.25*d),a=new Float64Array(i),o=f=>{let d=-1/0;for(let g of f)g>d&&(d=g);let u=0;for(let g of f)u+=Math.exp(g-d);return d+Math.log(u)};for(let f=0;f<i;f++){let d=Math.sqrt(1/(2*10**(s[f]/10))),u=2*d*d;for(let g=0;g<r;g++){let p=0;for(let _=0;_<e.length;_++){let m=n[_][g]===0?1:-1;for(let b=0;b<tr.x.length;b++){let y=e[_]+Math.SQRT2*d*tr.x[b],x=[],w=[];for(let F=0;F<e.length;F++)(n[F][g]===0?x:w).push(-((y-e[F])**2)/u);let v=o(x)-o(w),T=-m*v,S=T>0?T+Math.log1p(Math.exp(-T)):Math.log1p(Math.exp(T));p+=tr.w[b]*S/Math.LN2/Math.sqrt(Math.PI)}}a[f]+=1-p/e.length}a[f]=Math.min(1,Math.max(0,a[f]/r))}let h=new Float64Array(i),l=-1/0;for(let f=0;f<i;f++)l=Math.max(l,a[f]+f*1e-12),h[f]=l;let c={grid:s,mi:a,mono:h};return fa.set(t,c),c}function lc(t,e,n){if(t<=e[0])return n[0];let r=e.length;if(t>=e[r-1])return n[r-1];let i=0,s=r-1;for(;s-i>1;){let a=i+s>>1;e[a]<=t?i=a:s=a}return n[i]+(n[s]-n[i])*(t-e[i])/(e[s]-e[i])}var g0=(t,e)=>{let n=oc(t);return lc(e,n.grid,n.mi)},_0=(t,e)=>{let n=oc(t);return lc(e,n.mono,n.grid)},sn={1:[-.7,1.1,1.9,3.3,-2.9],2:[2,3.7,4.9,6.1,-.2],4:[7.4,9.7,10.7,12.3,5.2],6:[11.5,14.4,15.9,17.4,9.3],8:[15.9,19.5,20.8,23,13.7],10:[20.3,23.7,26.2,28.2,18.1]},m0={1:[13.4,13.4,13.4,13.4,13.4],2:[14.3,14.3,14.3,14.3,14.3],4:[15.3,16.3,17.3,19.5,15.3],6:[19.5,21.9,23.2,24.5,19.5],8:[23.2,25.8,28.5,31.2,23.2],10:[25.8,31.2,33.9,36.6,25.8]},b0={1:[3.2,3.2,3.2,3.3,3.2],2:[3,3,3,3,3],4:[2.7,2.5,2.4,1.9,2.7],6:[1.9,1.6,1.3,1.1,1.9],8:[1.2,1,.7,.5,1.2],10:[1,.7,.4,.2,1]},w0={1:[-.5,.8,1.8,3.1,-2.7],2:[1.9,3.8,4.5,6.1,-.3],4:[7.4,9.7,10.7,12.2,5.2],6:[11.8,14.7,16.2,17.7,9.6],8:[15.7,19.6,21.2,23.1,13.5],10:[20.2,24.4,26.4,28.5,18]},Ft=t=>[t,t,t,t,t],x0={1:Ft(21),2:Ft(23.9),4:Ft(29.6),6:Ft(35.8),8:Ft(39),10:Ft(39.2)},y0={1:Ft(1.6),2:Ft(1.2),4:Ft(.6),6:Ft(.2),8:Ft(0),10:Ft(0)},hc={leistung:[sn,m0,b0],sauber:[w0,x0,y0]},v0=4;function k0(t,e,n=0,r=0,i="leistung"){let s=10**(-hc[i][1][e][n]/10),a=10**(r/10),o=0,h=0;for(let l of t)for(let c of l){let f=Math.max(c,1e-12)*a,d=1/(1/f+s);o+=g0(e,10*Math.log10(Math.max(d,1e-6))),h++}return _0(e,o/h)}function mi(t,e){let n={};for(let r of Object.values(t.frames))r.pid===e&&(n[r.level_db]=n[r.level_db]||[]).push(Math.min(r.snr_db,35));return n[0]&&n[-12]?Math.min(1,Math.max(0,(Math.min(...n[0])-Math.min(...n[-12]))/12)):e!==0?mi(t,0):0}var S0=t=>Math.min(1,Math.max(0,(t-.25)/.65));function M0(t){let e=Object.keys(t.frames).map(Number).sort((s,a)=>s-a).map(s=>t.frames[s]),n=e.filter(s=>s.snr_db>=10).map(s=>s.dip),r=n.length?Math.max(...n):0,i=e.filter(s=>s.pid===J[0][0]&&s.level_db===J[0][1]);return i.length>=2&&(r=Math.max(r,Math.abs(Math.min(i[0].snr_db,ua)-Math.min(i[i.length-1].snr_db,ua))-1)),Math.min(6,Math.max(0,r))}function bi(t,e=2,n=null,r=null,i=null){r=r==null?M0(t):+r;let s=e+r,a=new Map;for(let u of Object.keys(t.frames).map(Number).sort((g,p)=>g-p)){let g=t.frames[u],p=g.pid+"|"+g.level_db;a.has(p)||a.set(p,[]),a.get(p).push(g)}let o=n||{},h={};for(let u of a.values()){let g=u[0].pid;h[g]=g in o?o[g]:mi(t,g)}let l=[],c=[...a.keys()].sort((u,g)=>{let[p,_]=u.split("|").map(Number),[m,b]=g.split("|").map(Number);return p-m||b-_});for(let u of c){let g=a.get(u),p=g[0].pid,_=g[0].level_db,m=S0(h[p]),b=null,y={};for(let w of St)for(let v=0;v<bt.length;v++){let T=ke(p,w,v)/1e3;for(let[S,[F,,B]]of Object.entries(hc)){let z=Math.min(B[w][v],v0)*m,M=Math.min(...g.map(k=>k0(k.snr,w,v,z,S))),I=M-F[w][v],A=w+","+v;(!(A in y)||I>y[A][1])&&(y[A]=[M,I,S]),I>=s&&(!i||i.has(`${p},${w},${v}`))&&(!b||T>b.kbps+1e-9||Math.abs(T-b.kbps)<=1e-9&&I>b.reserve)&&(b={b:w,ri:v,kbps:T,reserve:I,gain:z,spitze:S})}}let x={tidx:g[0].tidx,pid:p,level_db:_,snr_db:Math.min(...g.map(w=>w.snr_db)),decoded:g.every(w=>w.decoded),b:null,ri:null,kbps:0,reserve:null,gain:0,spitze:"leistung"};b&&Object.assign(x,b),l.push(x)}let f=l.filter(u=>u.b!=null),d=null;for(let u of f){let g=[Math.round(u.kbps*1e6),Math.round(u.reserve*2),u.level_db];if(!d){d=u;continue}let p=[Math.round(d.kbps*1e6),Math.round(d.reserve*2),d.level_db];(g[0]>p[0]||g[0]===p[0]&&(g[1]>p[1]||g[1]===p[1]&&g[2]>p[2]))&&(d=u)}return{rows:l,best:d,margin:e,fluct:r,slopes:h}}var cc=4<<20,_a=512,nr=new Uint8Array(512),wi=new Uint8Array(256);(()=>{let t=1;for(let e=0;e<255;e++)nr[e]=t,wi[t]=e,t<<=1,t&256&&(t^=285);for(let e=255;e<510;e++)nr[e]=nr[e-255]})();var A0=t=>nr[(255-wi[t])%255];function xi(t,e){let n=new Uint8Array(e.length);if(!t)return n;let r=wi[t];for(let i=0;i<e.length;i++){let s=e[i];n[i]=s?nr[(r+wi[s])%255]:0}return n}var T0=t=>Uint8Array.of(t>>>24,t>>>16&255,t>>>8&255,t&255);function fc(t,e,n){let r=rt(E(N("Tropfen/fountain/v1|"),t,T0(e)),n);return r.some(i=>i)||(r[e%n]=1),r}function E0(t,e,n){let r=t.length;if(n<r)return t[n];let i=fc(e,n,r),s=new Uint8Array(t[0].length);for(let a=0;a<r;a++)if(i[a]){let o=xi(i[a],t[a]);for(let h=0;h<s.length;h++)s[h]^=o[h]}return s}function F0(t,e){let n=t.length,r=t[0].length,i=t.map((a,o)=>{let h=new Uint8Array(r+e[o].length);return h.set(a),h.set(e[o],r),h}),s=0;for(let a=0;a<r;a++){let o=-1;for(let h=s;h<n;h++)if(i[h][a]){o=h;break}if(o<0)return null;o!==s&&([i[s],i[o]]=[i[o],i[s]]),i[s]=xi(A0(i[s][a]),i[s]);for(let h=0;h<n;h++)if(h!==s&&i[h][a]){let l=xi(i[h][a],i[s]);for(let c=0;c<l.length;c++)i[h][c]^=l[c]}s++}return i.slice(0,r).map(a=>a.slice(r))}var ma=class{constructor(e,n,r){this.K=e,this.T=n,this.sid=r,this.src=new Map,this.rep=new Map,this.result=null}get have(){return this.src.size+this.rep.size}missing(){return this.result?0:this.have<this.K?this.K-this.have:1}add(e,n){if(this.result)return!0;if(n.length!==this.T)throw new Error("Fountain: Paketl\\xE4nge passt nicht zur Sitzung");return(e<this.K?this.src:this.rep).set(e,n),this._try()}_try(){let{K:e,T:n}=this;if(this.src.size===e)return this.result=E(...Array.from({length:e},(l,c)=>this.src.get(c))),!0;if(this.have<e)return!1;let r=[];for(let l=0;l<e;l++)this.src.has(l)||r.push(l);let i=[...this.rep.keys()].sort((l,c)=>l-c),s=[],a=[];for(let l of i){let c=fc(this.sid,l,e),f=Uint8Array.from(this.rep.get(l));for(let[d,u]of this.src)if(c[d]){let g=xi(c[d],u);for(let p=0;p<n;p++)f[p]^=g[p]}a.push(f),s.push(Uint8Array.from(r,d=>c[d]))}let o=F0(s,a);if(!o)return!1;let h=new Map(this.src);return r.forEach((l,c)=>h.set(l,o[c])),this.result=E(...Array.from({length:e},(l,c)=>h.get(c))),!0}},ba=1,wa=2;var xa=8,ki={1:"Stufe-2/3-Nachricht",2:"Stufe-1-Text",3:"Schl\\xFCsselbund",8:"Datei"},an=24;function D0(t,e,n,r,i,s,a){let o=new Uint8Array(an),h=new DataView(o.buffer);return o[0]=84,o[1]=70,o[2]=1,o[3]=t,o.set(e,4),h.setUint32(12,n),h.setUint16(16,r),o[18]=i>>>16,o[19]=i>>>8&255,o[20]=i&255,o[21]=s>>>16,o[22]=s>>>8&255,o[23]=s&255,E(o,a)}function N0(t){if(t.length<an||t[0]!==84||t[1]!==70||t[2]!==1)throw new Error("Sitzungspaket: unbekanntes Format");let e=new DataView(t.buffer,t.byteOffset,t.byteLength),n=t[3],r=t.slice(4,12),i=e.getUint32(12),s=e.getUint16(16),a=t[18]<<16|t[19]<<8|t[20],o=t[21]<<16|t[22]<<8|t[23];if(!(n in ki)||s<1||s>_a||a<1||t.length!==an+a)throw new Error("Sitzungspaket: ung\\xFCltige Kopfdaten");if(i>s*a||i>cc||(s-1)*a>=Math.max(i,1)&&s>1)throw new Error("Sitzungspaket: L\\xE4ngenangaben widerspr\\xFCchlich");return{itype:n,sid:r,total:i,K:s,T:a,esi:o,data:t.slice(an)}}function z0(t,e,n,r){let[i,s]=bt[n],a=Math.floor(et*i/s),o=Mt(t,e,n,Math.floor(a*3/8))-Mt(t,e,n,Math.floor(a*2/8)),h=Math.max(1,Math.round(Math.max(r-.25,.5)/Math.max(o,.001)));return Math.floor(h*a/8)-4-an}var yi=class{constructor(e,n,r,i,s,a=12,o="leistung"){if(!e.length)throw new Error("Sitzung: leere Nutzlast");if(e.length>cc)throw new Error("Sitzung: zu gro\\xDF");Object.assign(this,{payload:e,itype:n,pid:r,b:i,ri:s,spitze:o});let h=Math.max(1,Math.ceil(e.length/z0(r,i,s,a)));h>_a&&(h=_a);let l=Math.ceil(e.length/h);this.K=h,this.T=l,this.sid=Z(8);let c=new Uint8Array(h*l);c.set(e),this.source=Array.from({length:h},(f,d)=>c.subarray(d*l,(d+1)*l)),this.nextEsi=h}packet(e){return D0(this.itype,this.sid,this.payload.length,this.K,this.T,e,E0(this.source,this.sid,e))}firstBatch(e){let n=e<=0?0:Math.max(1,Math.ceil(this.K*e/100));return[...Array.from({length:this.K},(r,i)=>i),...this.more(n)]}more(e){let n=[];for(let r=0;r<Math.max(0,e);r++)n.push(this.nextEsi+r);return this.nextEsi+=Math.max(0,e),n}frameSeconds(){return Mt(this.pid,this.b,this.ri,an+this.T)}signals(e,n,r,i,s=0,a=null,o=0){let h=this.frameSeconds(),l,c;s>0?(l=Math.max(1,Math.floor((s-(a??r)-o-.15)/h)),c=Math.max(1,Math.floor((s-r-.15)/h))):l=c=Math.max(1,e.length);let f=[e.slice(0,l)];for(let d=l;d<e.length;d+=c)f.push(e.slice(d,d+c));return f.map((d,u)=>Cn(d.map(g=>[this.packet(g),Zr]),this.pid,this.b,this.ri,n,u===0&&a!=null?a:r,i,null,this.spitze))}},vi=class{constructor(){this.sessions=new Map}add(e){let n=N0(e),r=K(n.sid),i=this.sessions.get(r);if(!i)i={dec:new ma(n.K,n.T,n.sid),itype:n.itype,total:n.total,K:n.K,T:n.T,sid:n.sid},this.sessions.set(r,i);else if(i.K!==n.K||i.T!==n.T||i.total!==n.total||i.itype!==n.itype)throw new Error("Sitzungspaket widerspricht fr\\xFCheren Paketen derselben Sitzung");return[i.dec.add(n.esi,n.data),i]}payload(e){return e.dec.result.slice(0,e.total)}missingText(e){return`Sitzung ${K(e.sid).slice(0,8)} (${ki[e.itype]||"?"}): ${e.dec.have} von ${e.K} n\\xF6tigen Paketen \\u2013 es fehlen noch ${e.dec.missing()}.`}};var ya=[0,2,3,6],R0=[0,2,0];function ir(t=ya){let e=0;for(let n of t){let r=J[n][0];e+=Mt(r,2,0,er(r).length)}return e}var I0=t=>{let e=0;for(let i of t)e+=i.length;let n=new Float64Array(e),r=0;for(let i of t)n.set(i,r),r+=i.length;return n};function O0(t,e){let n=t.slice().sort((a,o)=>a-o);if(!n.length)return NaN;let r=(n.length-1)*e/100,i=Math.floor(r),s=Math.ceil(r);return n[i]+(n[s]-n[i])*(r-i)}var va=class{constructor(e,n=300){this.fs=e|0,this.maxFrameS=n,this.buf=new Float32Array(0),this.chunks=[],this.base=0,this.cursor=0,this.total=0,this.muteUntil=0,this.pendingEnd=null,this.levels=[]}now(){return this.total/this.fs}feed(e){if(!e.length)return;let n=Float32Array.from(e);if(this.muteUntil>this.total){let r=Math.min(n.length,this.muteUntil-this.total);n.fill(0,0,r)}else{let r=0;for(let i of n)r+=i*i;for(r/=n.length,this.levels.push([this.total,10*Math.log10(r+1e-14)]);this.levels.length&&this.levels[0][0]<this.total-30*this.fs;)this.levels.shift()}this.chunks.push(n),this.total+=n.length}mute(e){this.muteUntil=Math.max(this.muteUntil,this.total+Math.floor(e*this.fs))}busy(){return this.pendingEnd!==null&&this.total<this.pendingEnd}carrier(){let e=this.levels.filter(([i])=>i>=this.total-Math.floor(.3*this.fs)).map(i=>i[1]);if(this.levels.length<20||!e.length)return!1;let n=O0(this.levels.map(i=>i[1]),10),r=10*Math.log10(e.reduce((i,s)=>i+10**(s/10),0)/e.length);return r>n+10&&r>-55}channelBusy(){return this.busy()||this.carrier()}levelDb(){let e=Math.floor(.3*this.fs),n=[],r=0;for(let a of[...this.chunks,this.buf].reverse()){let o=a.subarray(Math.max(0,a.length-(e-r)));if(n.push(o),r+=o.length,r>=e)break}let i=0,s=0;for(let a of n)for(let o of a)i+=o*o,s++;return 20*Math.log10(Math.max(s?Math.sqrt(i/s):0,1e-6))}_merge(){if(!this.chunks.length)return;let e=this.buf.length;for(let i of this.chunks)e+=i.length;let n=new Float32Array(e);n.set(this.buf);let r=this.buf.length;for(let i of this.chunks)n.set(i,r),r+=i.length;this.buf=n,this.chunks=[]}poll(){let e=this.fs,n=this.total;if(this.pendingEnd!==null&&n<this.pendingEnd)return[];if(n-this.cursor<Math.floor(.4*e))return[];this._merge();let r=Math.max(this.base,this.cursor-Math.floor(.3*e)),i=pl(Float64Array.from(this.buf.subarray(r-this.base)),e),s=[],a=Math.max(this.cursor,n-Math.floor(.8*e));this.pendingEnd=null;for(let h of i){let l=r+Math.floor(h.t_start*e),c=r+Math.ceil(h.t_end*e);if(c<=this.cursor+Math.floor(.05*e))continue;let f={t_start:l/e,t_end:c/e,hdr:h.hdr,pid:h.pid};if((c-l)/e>this.maxFrameS){f.error=`Rahmen zu lang f\\xFCr den Live-Empfang (${Math.round((c-l)/e)} s).`,s.push(f),a=Math.max(a,l+Math.floor(.1*e));continue}if(c+Math.floor(.15*e)>n){a=Math.max(this.cursor,l-Math.floor(.25*e)),this.pendingEnd=c+Math.floor(.15*e);break}let d=Math.max(this.base,l-Math.floor(.3*e)),u=Math.min(n,c+Math.floor(.15*e)),g=Float64Array.from(this.buf.subarray(d-this.base,u-this.base));try{if(h.hdr.ptype===qe)f.test=ac(g,e);else{let p=dl(g,e);delete p.t_start,delete p.t_end,Object.assign(f,p)}}catch(p){if(p instanceof ht||p instanceof Error)f.error=p.message;else throw p}s.push(f),a=Math.max(a,c)}this.cursor=a;let o=this.cursor-Math.floor(1*e)-this.base;return o>0&&(this.buf=this.buf.slice(o),this.base+=o),s}},Si=class{constructor(e=48e3,n=.5,r=0,i=1,s=300){this.fs=e|0,this.rx=new va(e,s),this.collector=new vi,this.leadS=n,this.levelDb=r,this.guardS=i,this.autoReply=!1,this.sender=null,this.tx=[],this.events=[],this.probe=null,this.incoming=new Map}now(){return this.rx.now()}feed(e){this.rx.feed(e)}send(e,n){this.tx.push([e,n])}log(e){this.events.push(["log",e])}_jitter(){return this.station||(this.station=K(Z(2))),parseInt(this.station,16)%8*.25}idle(e,n){return e>=n+this.guardS&&!this.rx.channelBusy()}channelBusy(){return this.rx.channelBusy()}startSender(e){this.sender=e,e.start()}step(){for(let r of this.rx.poll())this._handle(r);let e=this.now();this.sender&&this.sender.tick(e),this.autoReply&&this._responderTick(e);let n=this.events;return this.events=[],n}_handle(e){if("error"in e){this.events.push(["fehler",e]);return}if("test"in e){this.events.push(["test",e]),this._probeAdd(e);return}let n=e.ptype;if(n===Hr){let r;try{r=ic(e.payload)}catch(i){this.events.push(["fehler",{...e,error:i.message}]);return}this.events.push(["steuer",r]),this.sender&&this.sender.onCtrl(r,e.t_end),this.autoReply&&this._responderCtrl(r,e)}else if(n===Zr){let r,i;try{[r,i]=this.collector.add(e.payload)}catch(o){this.events.push(["fehler",{...e,error:o.message}]);return}let s=K(i.sid);this.incoming.has(s)||this.incoming.set(s,{end:null,last_end:0,done:!1,replied:!1});let a=this.incoming.get(s);a.last_end=Math.max(a.last_end,e.t_end),r?a.done?a.replied=!1:(a.done=!0,a.replied=!1,this.events.push(["sitzung",{itype:i.itype,payload:this.collector.payload(i),sid:s,pakete:i.dec.have,K:i.K,info:e}])):this.events.push(["sitzung_teil",this.collector.missingText(i)])}else{if(n===Ze)return;this.events.push(["nachricht",e])}}_sendCtrl(e,n){this.send(_i(e,this.fs,this.leadS,this.levelDb),n)}_responderCtrl(e,n){if(e.typ==="ruf"){let r=(Array.isArray(e.probe)?e.probe:[]).filter(i=>Number.isInteger(i)&&i>=0&&i<J.length).slice(0,J.length);this.probe={sid:String(e.sid??"").slice(0,32),tids:new Set(r),meas:{},last_end:n.t_end,deadline:n.t_end+ir(r)+2.5},this.log(`Ruf empfangen \\u2013 messe die Probe (${r.length} Testrahmen).`)}else if(e.typ==="daten"){let r=String(e.sid??"").slice(0,32),i=e.dauer;if(!(typeof i=="number"&&i>=0&&i<3600))return;this.incoming.has(r)||this.incoming.set(r,{end:null,last_end:0,done:!1,replied:!1});let s=this.incoming.get(r);s.end=n.t_end+i,s.last_end=Math.max(s.last_end,n.t_end),s.replied=!1}}_probeAdd(e){let n=this.probe;if(n){for(let[r,i]of Object.entries(e.test.frames))n.tids.has(+r)&&(n.meas[r]=i);n.last_end=Math.max(n.last_end,e.t_end)}}_responderTick(e){let n=this.probe;if(n&&!this.rx.channelBusy()&&(Object.keys(n.meas).length>=n.tids.size&&[...n.tids].every(r=>r in n.meas)&&this.idle(e,n.last_end)||e>n.deadline)){this.probe=null;let r={frames:n.meas,clipped:0,fs:this.fs},i=Object.keys(n.meas).length?sc(r,bi(r)):{typ:"bericht",v:1,empf:null,zeilen:[],margin:2,fluct:0};i.sid=n.sid;let s=ga(i);this.log("Bericht gesendet: "+(s?`P${s.pid}, ${s.b} Bit/Symbol, Rate-Index ${s.ri} (${s.kbps.toFixed(1)} kbit/s)`:"keine Einstellung sicher")),this._sendCtrl(i,"Antwort: Bericht zur Probe")}for(let[r,i]of this.incoming){if(i.replied)continue;let s=Math.max(i.end||0,i.last_end);if(i.done)this.idle(e,s+this._jitter())&&(i.replied=!0,this._sendCtrl({typ:"ok",sid:r,von:this.station},"Antwort: OK (vollst\\xE4ndig)"));else if(e>=s+this._jitter()+(i.end!==null?this.guardS+1:3)&&!this.rx.channelBusy()){let a=[...this.collector.sessions.values()].find(h=>K(h.sid)===r),o=a?a.dec.missing():-1;i.replied=!0,this.log(`Nachschub angefordert: es fehlen ${o>=0?o:"alle"} Pakete.`),this._sendCtrl({typ:"nachschub",sid:r,fehlen:o,von:this.station},"Antwort: Nachschub anfordern")}}}},rr=class{constructor(e,n,r,{mode:i=null,probe:s=!0,extraPct:a=10,frameS:o=8,maxRounds:h=4,timeoutS:l=10,maxWavS:c=0,confirm:f=!0}={}){if(!s&&!i)throw new Error("Live-Senden: ohne Probe wird eine Einstellung gebraucht.");Object.assign(this,{eng:e,payload:n,itype:r,mode:i,probe:s,extraPct:a,frameS:o,maxRounds:h,timeoutS:l,maxWavS:c,confirm:f}),this.state="neu",this.rounds=0,this.probes=0,this.sess=null,this.tWait=null,this.todo=null,this.sid=K(Z(4)),this.sentPackets=0}get finished(){return["fertig","fehler","abgebrochen"].includes(this.state)}_wait(e){this.tWait=this.eng.now()+e+this.timeoutS+Math.random()*1.5}start(){this.probe?this._sendProbe():this._beginData(this.mode,"eingestellte Einstellung")}cancel(){this.finished||(this.state="abgebrochen",this.eng.log("Live-Senden abgebrochen."))}_sendProbe(){let e=this.eng;this.probes++;let n=rn(e.fs,e.leadS,{typ:"ruf",sid:this.sid,probe:ya},ya,e.levelDb);e.send(n,"Auto-Rate: Ruf + Probe"),this.state="probe",this._wait(n.length/e.fs),e.log("Auto-Rate: Probe gesendet, warte auf den Bericht der Gegenstelle \\u2026")}_beginData(e,n){let r=this.eng,[i,s,a]=e,o=e[3]||"leistung";this.sess=new yi(this.payload,this.itype,i,s,a,this.frameS,o),this.state="daten",r.log(`Sende ${ki[this.itype]||"Daten"} (${this.payload.length} Byte, ${this.sess.K} Pakete) mit P${i}, ${s} Bit/Symbol, Rate-Index ${a} (${n}).`),this._sendData(this.sess.firstBatch(this.extraPct),"Daten")}_announce(e,n){let r=this.eng;return _i({typ:"daten",sid:K(this.sess.sid),n:e,dauer:Math.round(n*100)/100,K:this.sess.K},r.fs,r.leadS,r.levelDb)}_sendData(e,n){let r=this.eng,i=this._announce(e.length,9999.99).length/r.fs,s=this.sess.signals(e,r.fs,r.leadS,r.levelDb,this.maxWavS,0,i),a=s.reduce((h,l)=>h+l.length,0)/r.fs+1*(s.length-1),o=this._announce(e.length,a);s.forEach((h,l)=>r.send(l===0?I0([o,h]):h,`${n} (${e.length} Pakete)`+(s.length>1?`, Teil ${l+1} von ${s.length}`:""))),this.sentPackets+=e.length,this.confirm?this._wait(o.length/r.fs+a):(this.state="fertig",r.log("Gesendet (ohne Best\\xE4tigung)."))}_later(e,n){this.todo=[e,n+this.eng.guardS]}onCtrl(e,n){let r=this.eng;if(this.state==="probe"&&e.typ==="bericht"&&e.sid===this.sid){let i=ga(e);if(this.state="start",!i)r.log("Auto-Rate: keine Einstellung sicher \\u2013 versuche die robusteste (P0, QPSK 1/2)."),this._later(()=>this._beginData(R0,"robusteste Einstellung"),n);else{r.log(`Auto-Rate: Bericht erhalten \\u2013 ${i.kbps.toFixed(1)} kbit/s mit ${i.reserve.toFixed(1)} dB Reserve m\\xF6glich.`);let s=[i.pid,i.b,i.ri,i.spitze];this._later(()=>this._beginData(s,`Empfehlung der Gegenstelle, ${i.kbps.toFixed(1)} kbit/s`),n)}}else if((this.state==="daten"||this.state==="sammeln")&&this.sess&&e.sid===K(this.sess.sid)){if(e.typ==="ok")(this.oks=this.oks||new Set).add(String(e.von||"?").slice(0,8)),this.state==="daten"?(this.state="sammeln",this.todo=null,this.tWait=n+r.guardS+3,r.log(`Gegenstelle best\\xE4tigt: vollst\\xE4ndig empfangen (${this.sentPackets} Pakete gesendet, n\\xF6tig ${this.sess.K}).`)):this.tWait=Math.max(this.tWait||0,n+r.guardS+2);else if(e.typ==="nachschub"&&this.state==="sammeln"&&!this.todo){let i=e.fehlen;this.state="daten",this._later(()=>this._more(i),n)}else if(e.typ==="nachschub"&&!this.todo){let i=e.fehlen;this._later(()=>this._more(i),n)}}}_more(e){let n=this.eng;if(this.rounds++,this.rounds>this.maxRounds){this.state="fehler",n.log("Zu viele Runden ohne Best\\xE4tigung \\u2013 abgebrochen.");return}let i=Number.isInteger(e)&&e>0&&e<=this.sess.K?e:Math.max(1,Math.ceil(this.sess.K*.25));i+=Math.max(1,Math.floor(i/4)),n.log(`Nachschub: sende ${i} weitere Pakete (Runde ${this.rounds} von ${this.maxRounds}).`),this._sendData(this.sess.more(i),`Nachschub, Runde ${this.rounds}`)}tick(e){if(!this.finished){if(this.todo){let[n,r]=this.todo;e>=r&&!this.eng.channelBusy()&&(this.todo=null,n());return}if(!(this.tWait===null||e<this.tWait||this.eng.channelBusy())){if(this.state==="sammeln"){this.state="fertig";let n=this.oks?this.oks.size:0;n>1&&this.eng.log(`${n} Empf\\xE4nger haben best\\xE4tigt (${[...this.oks].sort().join(", ")}).`);return}if(this.state==="probe"){if(this.probes>=2){this.mode?(this.eng.log("Auto-Rate: kein Bericht \\u2013 sende mit der eingestellten Einstellung."),this._beginData(this.mode,"eingestellte Einstellung, kein Bericht")):(this.state="fehler",this.eng.log("Auto-Rate: keine Antwort der Gegenstelle \\u2013 abgebrochen."));return}this.eng.log("Auto-Rate: keine Antwort \\u2013 die Probe wird wiederholt."),this._sendProbe()}else this.state==="daten"&&(this.eng.log("Keine Best\\xE4tigung erhalten."),this._more(null))}}}};var Ht={walkie:[[1,1,0],[0,1,1],[0,2,0],[0,2,2],[0,4,0],[0,4,2],[0,6,1],[0,6,2],[0,8,1],[0,8,2]],fm:[[0,1,1],[0,2,0],[2,2,0],[2,2,2],[2,4,0],[2,4,2],[2,6,1],[2,6,2],[2,8,1],[2,8,2]],am:[[1,1,0],[0,1,0],[0,1,2],[0,2,0],[0,2,1],[0,2,2],[0,4,0],[0,4,1],[0,4,2],[0,6,1]],chat:[[1,1,0],[0,1,0],[0,1,2],[0,2,0],[0,2,2],[2,2,0],[0,4,0],[2,2,2],[0,4,2],[2,4,0]]},uc=t=>t in Ht?new Set(Ht[t].map(e=>e.join(","))):null,Mi=t=>t in Ht?[...new Set(Ht[t].map(e=>e[0]))].sort():[0,1,2];var C0=(t,e,n)=>`${(ke(t,e,n)/1e3).toFixed(1).replace(".",",")} kbit/s`;var Ai=t=>`${tl[t.b]} ${el[t.ri]} \\xB7 P${t.pid} \\xB7 ${C0(t.pid,t.b,t.ri)}`;var Ti=N("Tropfen3.5/Direktverbindung"),cr=N("Tropfen3.6/Direktverbindung"),xt=16;var gc=32,L0=1184,B0=1088;var fr=!0,Ei=(t,e)=>yo(t,e).slice(0,xt),or=(t,e)=>{if(t.length!==e.length)return!1;let n=0;for(let r=0;r<t.length;r++)n|=t[r]^e[r];return n===0},hn=t=>K(t).toUpperCase().match(/.{4}/g).join("-"),lr=class{constructor(e,n=!1){let r=E(ye("S1",e.s1_master),ye("S2",e.s2_master),Mn(e.s3_master,ve(e.s3_zusatzschluessel||"")));this.root=ct(r,Ti,E(Ti,N("|root")),64),this.kStatic=ct(this.root,new Uint8Array(0),E(Ti,N("|static")),32),this.fingerprint=e.fingerabdruck||"",this.fp=ct(this.root,new Uint8Array(0),E(Ti,N("|kennung")),8),this.kennung=hn(this.fp),this.public=!!n,this.name=e.name||""}tagStatic(e){return Ei(this.kStatic,e)}checkStatic(e,n){return or(Ei(this.kStatic,e),n)}},ur=(t,e)=>ct(t,e,E(cr,N("|session")),192),Re=class{constructor(e,n){if(e.length!==192)throw new Error("Sitzungsschl\\xFCssel: falsche L\\xE4nge");this.root=e.slice(0,64);let r=e.slice(64,96),i=e.slice(96,128),s=e.slice(128,160),a=e.slice(160,192);this.initiator=!!n,[this.macTx,this.macRx]=n?[r,i]:[i,r],[this.encTx,this.encRx]=n?[s,a]:[a,s]}tag(e){return Ei(this.macTx,e)}check(e,n){return or(Ei(this.macRx,e),n)}seal(e,n,r){return vt(e,n,r,this.encTx)}open(e,n,r){let i=kt(e,n,r,this.encRx);if(!i){let s=new Error("Authentifizierung fehlgeschlagen");throw s.crypto=!0,s}return i}},U0=t=>Uint8Array.of(t>>>24,t>>>16&255,t>>>8&255,t&255),dr=(...t)=>mt(E(cr,N("|transkript"),...t.flatMap(e=>[U0(e.length),e]))),Aa=(t,e,n)=>mt(E(cr,N("|festlegung"),t,e,n));function _c(t,e,n){let r=ct(t,E(e,n),E(cr,N("|vergleichscode")),8),i=0n;for(let a of r)i=i<<8n|BigInt(a);let s=String(i%1000000n).padStart(6,"0");return s.slice(0,3)+" "+s.slice(3)}var dc="ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789";function P0(t,e){let n=0n;for(let a of t)n=n<<8n|BigInt(a);let r=BigInt(dc.length),i=[];for(let a=0;a<e*5;a++)i.push(dc[Number(n%r)]),n/=r;let s=[];for(let a=0;a<i.length;a+=5)s.push(i.slice(a,a+5).join(""));return s.join("-")}function mc(t,e,n){let r=ct(t,E(e,n),E(cr,N("|schluesselbund")),256);return[6,6,9,9].map((i,s)=>P0(r.slice(s*64,(s+1)*64),i))}var Dt=(1n<<255n)-19n,K0=121665n,Lt=t=>{let e=t%Dt;return e<0n?e+Dt:e};function $0(t,e){let n=1n;for(t=Lt(t);e>0n;)e&1n&&(n=n*t%Dt),t=t*t%Dt,e>>=1n;return n}var pc=t=>{let e=0n;for(let n=t.length-1;n>=0;n--)e=e<<8n|BigInt(t[n]);return e},j0=(t,e=32)=>{let n=new Uint8Array(e);for(let r=0;r<e;r++)n[r]=Number(t&255n),t>>=8n;return n};function bc(t,e){let n=Uint8Array.from(t);n[0]&=248,n[31]&=127,n[31]|=64;let r=pc(n),i=Uint8Array.from(e);i[31]&=127;let s=Lt(pc(i)),a=1n,o=0n,h=s,l=1n,c=0n;for(let f=254n;f>=0n;f--){let d=r>>f&1n;c^=d,c&&([a,h]=[h,a],[o,l]=[l,o]),c=d;let u=Lt(a+o),g=u*u%Dt,p=Lt(a-o),_=p*p%Dt,m=Lt(g-_),b=Lt(h+l),x=Lt(h-l)*u%Dt,w=b*p%Dt;h=Lt((x+w)**2n),l=Lt(s*Lt((x-w)**2n)),a=g*_%Dt,o=m*Lt(g+K0*m)%Dt}return c&&([a,h]=[h,a],[o,l]=[l,o]),j0(a*$0(o,Dt-2n)%Dt)}var q0=(()=>{let t=new Uint8Array(32);return t[0]=9,t})();function Ta(){let t=Z(32);return[t,bc(t,q0)]}function Ea(t,e){if(e.length!==32)throw new Error("X25519: falsche L\\xE4nge");let n=bc(t,e);if(!n.some(r=>r))throw new Error("X25519: ung\\xFCltiger \\xF6ffentlicher Schl\\xFCssel");return n}var tt=3329,pr={768:{K:3,DU:10,DV:4},1024:{K:4,DU:11,DV:5}},Z0=1568,H0=1568,gr=t=>t===L0?768:t===Z0?1024:null,wc=t=>parseInt(t.toString(2).padStart(7,"0").split("").reverse().join(""),2),xc=(t,e)=>{let n=1;for(t%=tt;e>0;)e&1&&(n=n*t%tt),t=t*t%tt,e>>=1;return n},yc=Array.from({length:128},(t,e)=>xc(17,wc(e))),Y0=Array.from({length:128},(t,e)=>xc(17,2*wc(e)+1)),V0=3303,hr=t=>(t%tt+tt)%tt;function Fi(t){t=t.slice();let e=1;for(let n=128;n>=2;n>>=1)for(let r=0;r<256;r+=2*n){let i=yc[e++];for(let s=r;s<r+n;s++){let a=i*t[s+n]%tt;t[s+n]=hr(t[s]-a),t[s]=(t[s]+a)%tt}}return t}function ka(t){t=t.slice();let e=127;for(let n=2;n<=128;n<<=1)for(let r=0;r<256;r+=2*n){let i=yc[e--];for(let s=r;s<r+n;s++){let a=t[s];t[s]=(a+t[s+n])%tt,t[s+n]=hr(i*hr(t[s+n]-a))}}return t.map(n=>n*V0%tt)}function Di(t,e){let n=new Array(256);for(let r=0;r<128;r++){let i=t[2*r],s=t[2*r+1],a=e[2*r],o=e[2*r+1];n[2*r]=(i*a+s*o%tt*Y0[r])%tt,n[2*r+1]=(i*o+s*a)%tt}return n}var ze=(t,e)=>t.map((n,r)=>(n+e[r])%tt),X0=(t,e)=>t.map((n,r)=>hr(n-e[r]));function ln(t,e){let n=new Uint8Array(32*e),r=0;for(let i of t)for(let s=0;s<e;s++,r++)i>>s&1&&(n[r>>3]|=1<<(r&7));return n}function on(t,e){let n=new Array(256),r=0;for(let i=0;i<256;i++){let s=0;for(let a=0;a<e;a++,r++)s|=(t[r>>3]>>(r&7)&1)<<a;n[i]=e===12?s%tt:s}return n}var Sa=(t,e)=>t.map(n=>Math.floor((n*2**(e+1)+tt)/(2*tt))&(1<<e)-1),Ma=(t,e)=>t.map(n=>Math.floor((tt*n+(1<<e-1))/2**e));function G0(t){for(let e=504;;e+=168){let n=vo(t,e),r=[];for(let i=0;r.length<256&&i+3<=n.length;i+=3){let s=n[i]+256*(n[i+1]&15),a=(n[i+1]>>4)+16*n[i+2];s<tt&&r.push(s),a<tt&&r.length<256&&r.push(a)}if(r.length===256)return r}}function sr(t){let e=new Array(256);for(let n=0;n<256;n++){let r=0,i=0;for(let s=0;s<2;s++){let a=4*n+s,o=4*n+2+s;r+=t[a>>3]>>(a&7)&1,i+=t[o>>3]>>(o&7)&1}e[n]=hr(r-i)}return e}var ar=(t,e)=>rt(E(t,Uint8Array.of(e)),128),Fa=t=>{let e=ko(t);return[e.slice(0,32),e.slice(32)]},vc=(t,e)=>Array.from({length:e},(n,r)=>Array.from({length:e},(i,s)=>G0(E(t,Uint8Array.of(s,r)))));function W0(t,e=768){let{K:n}=pr[e],[r,i]=Fa(E(t,Uint8Array.of(n))),s=vc(r,n),a=0,o=[],h=[];for(let d=0;d<n;d++)o.push(sr(ar(i,a++)));for(let d=0;d<n;d++)h.push(sr(ar(i,a++)));let l=o.map(Fi),c=h.map(Fi),f=[];for(let d=0;d<n;d++){let u=c[d];for(let g=0;g<n;g++)u=ze(u,Di(s[d][g],l[g]));f.push(u)}return[E(...f.map(d=>ln(d,12)),r),E(...l.map(d=>ln(d,12)))]}function kc(t,e,n,r=768){let{K:i,DU:s,DV:a}=pr[r],o=Array.from({length:i},(b,y)=>on(t.subarray(384*y,384*(y+1)),12)),h=vc(t.subarray(384*i,384*i+32),i),l=0,c=[],f=[];for(let b=0;b<i;b++)c.push(sr(ar(n,l++)));for(let b=0;b<i;b++)f.push(sr(ar(n,l++)));let d=sr(ar(n,l)),u=c.map(Fi),g=[];for(let b=0;b<i;b++){let y=new Array(256).fill(0);for(let x=0;x<i;x++)y=ze(y,Di(h[x][b],u[x]));g.push(ze(ka(y),f[b]))}let p=Ma(on(e,1),1),_=new Array(256).fill(0);for(let b=0;b<i;b++)_=ze(_,Di(o[b],u[b]));let m=ze(ze(ka(_),d),p);return E(...g.map(b=>ln(Sa(b,s),s)),ln(Sa(m,a),a))}function Q0(t,e,n=768){let{K:r,DU:i,DV:s}=pr[n],a=Array.from({length:r},(c,f)=>Ma(on(e.subarray(32*i*f,32*i*(f+1)),i),i)),o=Ma(on(e.subarray(32*i*r,32*(i*r+s)),s),s),h=Array.from({length:r},(c,f)=>on(t.subarray(384*f,384*(f+1)),12)),l=new Array(256).fill(0);for(let c=0;c<r;c++)l=ze(l,Di(h[c],Fi(a[c])));return ln(Sa(X0(o,ka(l)),1),1)}function J0(t,e,n=768){let[r,i]=W0(t,n);return[r,E(i,r,Ir(r),e)]}function Sc(t=768){let e=Z(64),[n,r]=J0(e.slice(0,32),e.slice(32),t);return[r,n]}function tp(t){let e=gr(t.length);if(!e)throw new Error("ML-KEM: falsche Schl\\xFCssell\\xE4nge");for(let n=0;n<pr[e].K;n++){let r=t.subarray(384*n,384*(n+1));if(!or(ln(on(r,12),12),r))throw new Error("ML-KEM: ung\\xFCltiger Schl\\xFCssel")}return e}function ep(t,e){let n=gr(t.length)||768,[r,i]=Fa(E(e,Ir(t)));return[r,kc(t,e,i,n)]}function Mc(t){return tp(t),ep(t,Z(32))}function Ac(t,e){let n=t.length===3168?1024:768,{K:r}=pr[n];if(e.length!==(n===1024?H0:B0))throw new Error("ML-KEM: falsche Kapsell\\xE4nge");let i=t.subarray(0,384*r),s=t.subarray(384*r,768*r+32),a=t.subarray(768*r+32,768*r+64),o=t.subarray(768*r+64);if(!or(Ir(s),a))throw new Error("ML-KEM: privater Schl\\xFCssel besch\\xE4digt");let h=Q0(i,e,n),[l,c]=Fa(E(h,a)),f=rt(E(o,e),32),d=kc(s,h,c,n);return or(e,d)?l:f}var np="3.9.2",Ka=2,Tc=1,Ec=2,_r=3,Da=4,Yt=5,Fc=6,Dc=7,Uc={1:"Ruf",2:"Annahme",3:"Best\\xE4tigung",4:"Daten",5:"Quittung",6:"Trennen",7:"Abgelehnt"},Oi=1,dn=13,gt=240,pn=20,br=8,Ia=200,Ui=4096,zi=1,Ie=2,$a=4,pe=0,Nc=1,ue=2,Oa=Math.floor((8<<20)/gt),rp=16,ip=48,xr={0:0,1:3,2:6},sp=2,ap=[0,2,3,6],ge={pid:0,b:2,ri:0,spitze:"leistung",level_db:0},Ni=[ge,{...ge,b:1},{...ge,pid:1,b:1}],zc=2,op=6,lp=2,Ri=32768,Ci=256*2**30,Ca=16<<20,yr=64<<20,Pc=new TextDecoder("utf-8",{fatal:!0}),hp=new TextDecoder("utf-8"),un=t=>typeof t=="number"&&Number.isInteger(t),Li=t=>Uint8Array.of(t>>8&255,t&255),Kc=t=>Uint8Array.of(t>>>24,t>>>16&255,t>>>8&255,t&255),La=t=>{let e=new Uint8Array(8);return new DataView(e.buffer).setBigUint64(0,BigInt(t)),e},cn=t=>{let e=0;for(let i of t)e+=i.length;let n=new Float64Array(e),r=0;for(let i of t)n.set(i,r),r+=i.length;return n};function fn(t,e,n,r,i,s=0,a=null){let o=Math.max(0,Math.min(65535,Math.ceil(s*10))),h=E(Uint8Array.of(84,76,Ka,t,e),n,Li(r&65535),Li(o),i);return E(h,a?a(h):new Uint8Array(xt))}function cp(t){if(t.length<dn+xt||t[0]!==84||t[1]!==76||t[2]!==Ka||!(t[3]in Uc)||t[4]&~Oi)throw new Error("kein Rahmen der Direktverbindung");return{kind:t[3],init:!!(t[4]&Oi),link_id:t.slice(5,9),seq:t[9]<<8|t[10],rest_s:(t[11]<<8|t[12])/10,body:t.slice(dn,t.length-xt),signed:t.slice(0,t.length-xt),tag:t.slice(t.length-xt)}}var Ii=t=>wr.default.deflate(N(JSON.stringify(t)),{level:9});function $c(t,e=65536){let n;try{n=JSON.parse(Pc.decode(pa(t,e)))}catch{throw new Error("Inhalt unlesbar")}if(!n||typeof n!="object"||Array.isArray(n))throw new Error("Inhalt unlesbar");return n}var Na=t=>{try{return $c(t)}catch{return{}}};function za(t,e){if(t.length<e+2)throw new Error("zu kurz");let n=t[e]<<8|t[e+1];if(t.length<e+2+n)throw new Error("zu kurz");return[$c(t.slice(e+2,e+2+n)),t.slice(e+2+n)]}var Rc=t=>{let e=Ii(t);return E(Li(e.length),e)};function de(t,e=0,n=2**62){if(!un(t)||t<e||t>n)throw new Error("keine g\\xFCltige Zahl");return t}var fp=()=>Ci+Ui+16+16*(Math.floor(Ci/Ri)+2);function up(t,e,n,r,i,s,a){let o=new Uint8Array(pn),h=new DataView(o.buffer);h.setUint32(0,t),o[4]=e,h.setBigUint64(5,BigInt(n)),h.setUint16(13,r),h.setUint32(15,i>>>0),o[19]=s.length;let l=new Uint8Array(6*s.length),c=new DataView(l.buffer);return s.forEach(([f,d],u)=>{c.setUint32(6*u,f),c.setUint16(6*u+4,d)}),E(o,l,a)}function dp(t){if(t.length<pn)throw new Error("Datenrahmen zu kurz");let e=new DataView(t.buffer,t.byteOffset,t.byteLength),n=e.getUint32(0),r=t[4],i=Number(e.getBigUint64(5)),s=e.getUint16(13),a=e.getUint32(15),o=t[19];if(r&~(zi|Ie|$a)||!(i>0&&i<=fp())||!(s>=2&&s<=Ui)||!(o>0&&o<=br)||t.length<pn+6*o)throw new Error("Datenrahmen: ung\\xFCltige Kopfdaten");let h=Math.ceil(i/gt),l=[],c=pn,f=0;for(let p=0;p<o;p++){let _=e.getUint32(c),m=e.getUint16(c+4);if(c+=6,m===0||_<f||_+m>h)throw new Error("Datenrahmen: Segmentnummern ung\\xFCltig");l.push([_,m]),f=_+m}let d=t.slice(c),u=l.reduce((p,[,_])=>p+_,0)*gt,g=l[l.length-1];if(g[0]+g[1]===h&&(u-=gt-(i-(h-1)*gt)),d.length!==u)throw new Error("Datenrahmen: L\\xE4nge passt nicht");return{tid:n,flags:r,total:i,meta_len:s,batch:a,runs:l,payload:d}}function Ba(t){let e=[];for(let n of[...t].sort((r,i)=>r-i)){let r=e[e.length-1];r&&r[0]+r[1]===n?r[1]++:e.push([n,1])}return e}function Ic(t,e){for(let[n,r]of e){if(t<n)return!1;if(t<n+r)return!0}return!1}var Vt=t=>ke(t.pid,t.b,t.ri)/1e3,pp=()=>St.flatMap(t=>bt.map((e,n)=>[t,n])).sort((t,e)=>sn[t[0]][t[1]]-sn[e[0]][e[1]]);function Oc(t,e,n="frei"){let r=Ht[n];if(!r){let h=pp(),l=h.findIndex(([d,u])=>d===t.b&&u===t.ri);l<0&&(l=0);let[c,f]=h[Math.max(0,l-e)];return{...t,b:c,ri:f}}let i=r.findIndex(([h,l,c])=>h===t.pid&&l===t.b&&c===t.ri);if(i<0){let h=Vt(t)*1e3+1e-6;i=0,r.forEach((l,c)=>{ke(...l)<=h&&(i=c)})}let[s,a,o]=r[Math.max(0,i-e)];return{...t,pid:s,b:a,ri:o}}function mr(t,e){let n=Ht[e];if(!n)return null;let r=n.findIndex(([i,s,a])=>i===t.pid&&s===t.b&&a===t.ri);return r<0?null:r+1}function jc(t){if(!t||typeof t!="object")return null;let e=r=>typeof r=="number"?r:typeof r=="string"&&r.trim()!==""?Number(r):NaN,n={pid:Math.trunc(e(t.pid)),b:Math.trunc(e(t.b)),ri:Math.trunc(e(t.ri)),level_db:t.level_db==null?0:e(t.level_db),spitze:t.spitze==="sauber"?"sauber":"leistung"};return[n.pid,n.b,n.ri,n.level_db].some(r=>!Number.isFinite(r))||!(n.pid in se)||!St.includes(n.b)||!(n.ri>=0&&n.ri<bt.length)||!(n.level_db>=-40&&n.level_db<=0)?null:n}function Cc(t){if(t==null||t==="auto"||t===""||!Array.isArray(t)||t.length!==3)return null;let[e,n,r]=t.map(i=>Math.trunc(+i));return jc({pid:e,b:n,ri:r})?[e,n,r]:null}function Lc(t){if(t==null||t==="auto"||t===""||typeof t=="boolean")return null;let e=Math.trunc(+t);return Number.isFinite(e)&&e>=0&&e<bt.length?e:null}function Ra(t,e){if(!t||e==null||t.ri===e)return t;let n=sn[t.b][t.ri],r=St.filter(i=>sn[i][e]<=n+1e-9);return{...t,b:r.length?Math.max(...r):Math.min(...St),ri:e}}function Bc(t){return t in Ht?[xr[0],sp,...Mi(t).filter(e=>e!==0).map(e=>xr[e])]:[...ap]}var vr=class{constructor(e,n){if(!(n>=2&&n<=Ui))throw new Error("Datenstrom: Metadaten ung\\xFCltig");let r=n+16;if(e<r)throw new Error("Datenstrom: zu kurz");let i=e-r,s=Ri+16,a=Math.ceil(i/s);if(a&&i-(a-1)*s<17)throw new Error("Datenstrom: L\\xE4nge ung\\xFCltig");if(Object.assign(this,{total:e,metaLen:n,m0:r,step:s,ch:Ri}),this.content=i-16*a,this.content>Ci)throw new Error("Datenstrom: zu gro\\xDF");this.nchunks=a+1,this.nseg=Math.ceil(e/gt)}static totalFor(e,n){return e+16+n+16*Math.ceil(n/Ri)}chunkSpan(e){if(e===0)return[0,this.m0];let n=this.m0+(e-1)*this.step;return[n,Math.min(n+this.step,this.total)]}chunkAt(e){return e<this.m0?0:1+Math.floor((e-this.m0)/this.step)}segSpan(e){let n=e*gt;return[n,Math.min(n+gt,this.total)]}},qc=(t,e,n)=>E(N("TLv2"),Kc(t),La(e),Uint8Array.of(n?1:2),new Uint8Array(7)),Zc=(t,e,n,r,i)=>E(N("Tropfen3.6/Link|"),t,Uint8Array.of(i?1:2),Kc(e),La(n),La(r.total),Li(r.metaLen),Uint8Array.of(n===r.nchunks-1?1:0));function gp(t,e,n){let r=mt(E(N(`Tropfen/fid|${t}|${e}|`),n.subarray(0,65536),n.subarray(Math.max(0,n.length-65536))));return K(r).slice(0,32)}var _p=128<<20,Ua=class{constructor(e,n,r,i,s,a,o,h,l,c,f){Object.assign(this,{tid:e,art:n,name:r,typ:i,size:s,comp:f,meta:a,sess:o,linkId:h,fromInit:l,data:c}),this.lay=new vr(vr.totalFor(a.length,c.length),a.length),this.n=this.lay.nseg,this.nextNew=0,this.retx=new Set,this.inflight=new Map,this.base=0,this.have=0,this.done=!1,this.failed=null,this.cache=new Map}close(){}_plain(e){if(e===0)return this.meta;let[n,r]=this.lay.chunkSpan(e),i=(e-1)*this.lay.ch;return this.data.subarray(i,i+r-n-16)}sealed(e){let n=this.cache.get(e);if(n)return this.cache.delete(e),this.cache.set(e,n),n;for(n=this.sess.seal(this._plain(e),Zc(this.linkId,this.tid,e,this.lay,this.fromInit),qc(this.tid,e,this.fromInit)),this.cache.set(e,n);this.cache.size>ip;)this.cache.delete(this.cache.keys().next().value);return n}seg(e){let[n,r]=this.lay.segSpan(e),i=[],s=this.lay.chunkAt(n);for(;n<r;){let[a,o]=this.lay.chunkSpan(s),h=Math.min(r,o);i.push(this.sealed(s).subarray(n-a,h-a)),n=h,s++}return E(...i)}remaining(){return this.retx.size+(this.n-this.nextNew)}canSend(){return!this.done&&(this.retx.size>0||this.nextNew<Math.min(this.n,this.base+Oa))}take(e){let n=[...this.retx].sort((i,s)=>i-s).slice(0,e);for(let i of n)this.retx.delete(i);let r=Math.min(this.n,this.base+Oa);for(;n.length<e&&this.nextNew<r;)n.push(this.nextNew++);return n.sort((i,s)=>i-s)}onAck(e,n,r,i,s){e=Math.min(e,this.n),this.base=Math.max(this.base,e),this.have=Math.max(r,e),e>this.nextNew&&(this.nextNew=e);for(let[a,o]of[...this.inflight])a<e||Ic(a,n)?this.inflight.delete(a):(s==null||o<=s&&a<i)&&(this.inflight.delete(a),this.retx.add(a));this.retx.size&&(this.retx=new Set([...this.retx].filter(a=>!(a<e||Ic(a,n)))))}lost(e=null){for(let[n,r]of[...this.inflight])(e==null||r<=e)&&(this.inflight.delete(n),this.retx.add(n))}},Pa=class{constructor(e,n,r,i,s){this.lay=new vr(r,i),this.tid=n,this.flags=s,this.n=this.lay.nseg,this.upto=0,this.got=new Set,this.count=0,this.cbuf=new Map,this.cdone=new Uint8Array(this.lay.nchunks),this.ndone=0,this.meta=null,this.state=pe,this.grund="",this.mem=null,this.eng=e,this.resumed=0;let a=s&Ie?yr:Ca;if(this.lay.content>a){this.fail("zu gro\\xDF"+(s&Ie?" ohne Empfangsordner":" f\\xFCr eine Nachricht"));return}this.mem=new Uint8Array(this.lay.content)}fail(e){this.state=ue,this.grund=e,this.cleanup()}cleanup(e=!1){if(this.cbuf=new Map,!e||this.state!==pe||!this.meta||typeof this.meta.fid!="string"||!this.mem||!this.eng)return;let n=1;for(;n<this.lay.nchunks&&this.cdone[n];)n++;if(n<=1)return;let r=this.eng.parked||(this.eng.parked=new Map);r.set(this.meta.fid,{total:this.lay.total,metaLen:this.lay.metaLen,k:n,mem:this.mem});let i=0;for(let s of r.values())i+=s.mem.length;for(;i>_p&&r.size>1;){let[s,a]=r.entries().next().value;r.delete(s),i-=a.mem.length}}_tryResume(){let e=this.eng&&this.eng.parked,n=this.meta&&this.meta.fid;if(!e||typeof n!="string"||!e.has(n))return;let r=e.get(n);if(r.total!==this.lay.total||r.metaLen!==this.lay.metaLen)return;e.delete(n),this.mem=r.mem;for(let s=1;s<r.k;s++)this.cdone[s]||(this.cdone[s]=1,this.ndone++),this.cbuf.delete(s);let i=r.k<this.lay.nchunks?Math.floor(this.lay.chunkSpan(r.k)[0]/gt):this.lay.nseg;if(i>this.upto){let s=0;for(let a of this.got)a<i&&s++;for(this.count+=i-this.upto-s,this.got=new Set([...this.got].filter(a=>a>=i)),this.upto=i;this.got.has(this.upto);)this.got.delete(this.upto),this.upto++}this.resumed=(r.k-1)*this.lay.ch}get complete(){return this.state===pe&&this.ndone===this.lay.nchunks}report(){let e=Ba(this.got);if(e.length>Ia){e=e.slice(0,Ia);let n=e[e.length-1];return[this.upto,e,n[0]+n[1]]}return[this.upto,e,this.n]}add(e,n,r,i,s){let a=0,o=new Set,h=this.lay;for(let[l,c]of e)for(let f=l;f<l+c;f++){let[d,u]=h.segSpan(f),g=n.subarray(a,a+u-d);if(a+=u-d,!(this.state!==pe||f<this.upto||this.got.has(f)||f>=this.upto+Oa)){this.got.add(f),this.count++;for(let p=h.chunkAt(d);p<=h.chunkAt(u-1);p++){if(this.cdone[p])continue;let[_,m]=h.chunkSpan(p),b=this.cbuf.get(p);b||(b=new Uint8Array(m-_),this.cbuf.set(p,b));let y=Math.max(d,_),x=Math.min(u,m);b.set(g.subarray(y-d,x-d),y-_),o.add(p)}}}for(;this.got.has(this.upto);)this.got.delete(this.upto),this.upto++;for(let l of[...o].sort((c,f)=>c-f))this.state===pe&&!this.cdone[l]&&this._ready(l)&&this._finish(l,r,i,s)}_ready(e){let[n,r]=this.lay.chunkSpan(e);for(let i=Math.floor(n/gt);i<=Math.floor((r-1)/gt);i++)if(!(i<this.upto||this.got.has(i)))return!1;return!0}_finish(e,n,r,i){let s=this.cbuf.get(e);this.cbuf.delete(e);let a;try{a=n.open(s,Zc(r,this.tid,e,this.lay,i),qc(this.tid,e,i))}catch{this.fail("Block lie\\xDF sich nicht entschl\\xFCsseln (besch\\xE4digt oder manipuliert)");return}try{e===0?(this.meta=this._checkMeta(a),this._tryResume()):this.mem.set(a,(e-1)*this.lay.ch)}catch(o){this.fail(o.message);return}this.cdone[e]=1,this.ndone++}_checkMeta(e){let n;try{n=JSON.parse(Pc.decode(e))}catch{throw new Error("Metadaten unlesbar")}let r=n&&typeof n=="object"&&["text","datei"].includes(n.art)&&typeof(n.name??"")=="string"&&typeof(n.typ??"")=="string"&&typeof(n.zlib??!1)=="boolean",i=-1;if(r)try{i=de(n.groesse,0,Ci)}catch{r=!1}if(!r)throw new Error("Metadaten unvollst\\xE4ndig");if(n.art==="datei"!=!!(this.flags&Ie)||!!n.zlib!=!!(this.flags&$a))throw new Error("Metadaten passen nicht zum Datenstrom");if(!n.zlib&&i!==this.lay.content)throw new Error("Gr\\xF6\\xDFe passt nicht");if(n.zlib&&i>yr)throw new Error("entpackt zu gro\\xDF");if(n.art==="text"&&i>Ca)throw new Error("Nachricht zu gro\\xDF");return n}},Bi=class extends Si{constructor(e,n,{leadS:r=.5,levelDb:i=0,guardS:s=1,batchS:a=16,maxTxS:o=0,frameS:h=4.5,accept:l=!0,kex:c=!1,duplex:f=!1,stufen:d="frei",txFix:u="auto",rxFix:g="auto",txCr:p="auto",rxCr:_="auto"}={}){super(e,r,i,s),this.keys=n,this.accept=l,this.batchS=a,this.maxTxS=o,this.frameS=h,this.txFix=this.rxFix=null,this.txCr=this.rxCr=null,this.state="frei",this.duplex=!1,this.setOptions({kex:c,duplex:f,stufen:d,txFix:u,rxFix:g,txCr:p,rxCr:_}),this.state="frei",this.seq=0,this.nextTid=1,this.connectTries=0,this.tConnect=null,this.txEnd=0,this.jitter=Math.random()*.4,this.later=[],this.warnedOld=!1,this._resetLink()}_resetLink(){Object.assign(this,{linkId:null,sess:null,sessPre:null,nonceA:null,nonceB:null,initiator:!1,modus:null,modeKex:!1,kemUsed:!1,kemLvl:768,duplex:!1,sessStufen:this.stufen,xPriv:null,xpubSelf:null,xpubPeer:null,dh:null,kemSk:null,ekSelf:new Uint8Array(0),ekPeer:new Uint8Array(0),confirmCt:new Uint8Array(0),na:null,nb:null,commit:null,sas:null,bund:null,connectSigned:null,th1:null,peerKennung:null,confirmBody:null,confirmPending:!1,tConfirm:null,confirmTries:0,txMode:{...ge},peerMode:null,out:[],inc:new Map,doneIn:new Map,aborted:[],oweAck:!1,expectEnd:0,lastRx:0,waiting:!1,tWait:null,retries:0,batchOut:0,ackedBatch:0,batchEnds:new Map,peerBatch:0,peerBatchEnds:new Map,meas:{},hist:{},peerSlopes:null,margin:zc,rxOk:0,rxFail:0,handshake:null,lastSnr:null,testReq:!1,peerTest:!1,ctrlRobust:0,okTurns:0,lastDataBatch:0,testSent:!1,dxSaid:!1})}setOptions({kex:e,duplex:n,stufen:r,txFix:i,rxFix:s,txCr:a,rxCr:o}={}){if(e!=null&&(this.kex=!!e),n!=null){let h=!!n,l=h!==this.wantDuplex;this.wantDuplex=h,l&&this.state==="verbunden"&&(!h&&this.duplex&&this._setDuplex(!1,"Vollduplex aus \\u2013 ab jetzt wieder abwechselnd."),this.oweAck=!0)}if(r!=null&&(this.stufen=r in Ht?r:"frei"),a!=null&&(this.txCr=Lc(a)),o!=null){let h=Lc(o);h!==this.rxCr&&(this.rxCr=h,this.state==="verbunden"&&(this.oweAck=!0))}if(i!=null&&(this.txFix=Cc(i),this.txFix&&this.txMode)){let h={...this.txMode},[l,c,f]=this.txFix;this.txMode={...this.txMode,pid:l,b:c,ri:f},(h.pid!==l||h.b!==c||h.ri!==f)&&this.state==="verbunden"&&this.events.push(["link_tempo",{senden:{...this.txMode},kbps:Vt(this.txMode),vorher:h,stufe:mr(this.txMode,this.sessStufen),hand:!0}])}if(s!=null){let h=Cc(s);JSON.stringify(h)!==JSON.stringify(this.rxFix)&&(this.rxFix=h,this.state==="verbunden"&&(this.oweAck=!0))}}_setDuplex(e,n){this.duplex=e,this.waiting=!1,this.retries=0,this.ackedBatch=this.batchOut;for(let r of this.out)r.lost();this._say("verbunden",n)}requestTest(){return this.state!=="verbunden"?!1:(this.testReq=!0,this._say("verbunden","Qualit\\xE4tstest angefordert \\u2013 meine Proben gehen mit der n\\xE4chsten Sendung hinaus, die Gegenstelle antwortet mit ihren."),!0)}_ctrlMode(){return Ni[Math.max(0,Math.min(Ni.length-1,this.ctrlRobust))]}_testProbes(){return Mi(this.sessStufen).map(e=>xr[e])}setKeys(e){this.keys=e}_seq(){return++this.seq}_flags(){return this.initiator?Oi:0}_say(e,n){this.events.push(["link",{zustand:e,text:n}])}_setState(e,n){if(this.state=e,this._say(e,n),e==="verbunden"&&this.resend&&this.resend.length){let r=this.resend;this.resend=[];for(let[i,s,a,o]of r)try{this._queue("datei",i,s,a,o),this._say(e,`Setze \\u201E${i}\\u201C fort \\u2026`)}catch{}}}send(e,n){let r=this.now();this.txEnd=Math.max(r,this.txEnd)+e.length/this.fs+.3,super.send(e,n)}get connected(){return this.state==="verbunden"}get duplexActive(){return this.state==="verbunden"&&this.duplex}_allowed(){return uc(this.sessStufen)}status(){return{zustand:this.state,senden:{...this.txMode},kbps:Vt(this.txMode),empfangen:this.peerMode?{...this.peerMode}:null,reserve:this.margin,gegenstelle:this.peerKennung?hn(this.peerKennung):"",snr_db:this.lastSnr,modus:this.modus,duplex:this.duplex,stufen:this.sessStufen,sas:this.sas,pq:this.kemUsed,stufe:mr(this.txMode,this.sessStufen),hand_senden:this.txFix!=null,hand_empfangen:this.rxFix!=null,test:this.testReq,steuer:this.ctrlRobust,laufend:this.out.map(e=>({tid:e.tid,name:e.name,art:e.art}))}}connect(){if(["verbunden","verbindet","antwortet"].includes(this.state))return;this.later=this.later.filter(o=>!o[2].includes("trennen")),this._resetLink(),this.linkId=Z(4),this.nonceA=Z(16),this.initiator=!0,[this.xPriv,this.xpubSelf]=Ta(),this.connectTries++;let e=Bc(this.stufen),n={v:np,p:Ka,probe:e,kex:this.kex,kem:fr,kem1024:fr,duplex:this.wantDuplex,stufen:this.stufen,pub:!!this.keys.public},r=E(this.nonceA,this.keys.fp,this.xpubSelf,Ii(n)),i=rn(this.fs,0,null,e,this.levelDb),s=fn(Tc,Oi,this.linkId,this._seq(),r,i.length/this.fs,o=>this.keys.tagStatic(o));this.connectSigned=s.slice(0,s.length-xt);let a=cn([this._frames([s],ge,this.leadS),i]);this.send(a,"Verbindungsruf + Probe"),this._setState("ruft",`Rufe die Gegenstelle (Versuch ${this.connectTries}) \\u2026`),this.tConnect=this.now()+a.length/this.fs+18+Math.random()*2}disconnect(){let e=this.sess&&["verbunden","verbindet","antwortet"].includes(this.state);if(e){let n=fn(Fc,this._flags(),this.linkId,this._seq(),new Uint8Array(0),0,a=>this.sess.tag(a)),r=this._frames([n],this._ctrlMode(),this.leadS),i=this.now(),s=Math.max(this.expectEnd,this.lastRx)+this.guardS;this.duplexActive||!this.channelBusy()&&i>=s?(this.send(r,"Verbindung trennen"),s=i):this.later.push([Math.max(i,s),r,"Verbindung trennen"]),this.later.push([Math.max(i,s)+3+Math.random()*1.5,r,"Verbindung trennen (Wiederholung)"])}return this._drop("Verbindung getrennt."),!!e}_cleanupTransfers(e=!0){if(this.resend=this.resend||[],e)for(let n of this.out)!n.done&&n.art==="datei"&&this.resend.push([n.name,n.typ,n.comp?wr.default.inflate(n.data):n.data,n.comp]);this.resend=this.resend.slice(-16);for(let n of this.inc.values())n.cleanup(e)}_drop(e){let n=this.out.filter(i=>!i.done),r=[...this.inc.values()].filter(i=>i.state===pe);this._cleanupTransfers(),this.out=[],this.inc=new Map,this.oweAck=this.waiting=!1,this.handshake=null,n.length&&(e+=` ${n.length} ausgehende \\xDCbertragung(en) nicht zugestellt.`),r.length&&(e+=` ${r.length} eingehende \\xDCbertragung(en) unvollst\\xE4ndig \\u2013 Fertiges bleibt aufgehoben, es geht beim n\\xE4chsten Senden weiter.`),n.length&&(e+=" Nach dem Wiederverbinden sendet Tropfen sie automatisch weiter."),this._setState("getrennt",e),this.sess=this.sessPre=null,this.linkId=null,this.connectTries=0,this.confirmPending=!1}sendText(e){return this._queue("text","","",N(e),!0)}sendFile(e,n,r="",i=!1){return this._queue("datei",e,r,n,i)}cancel(e){let n=this.out.find(r=>r.tid===e);return n?(this.out=this.out.filter(r=>r!==n),this.aborted.push(e),this.aborted.length>8&&this.aborted.shift(),this.oweAck=!0,this.events.push(["link_abgebrochen",{tid:e,name:n.name,art:n.art,von:"ich"}]),!0):!1}_queue(e,n,r,i,s){if(this.state!=="verbunden"||!this.sess)throw new Error("Nicht verbunden \\u2013 erst \\u201EVerbinden\\u201C.");let a=i.length;if(e==="text"&&a>Ca)throw new Error("Nachricht zu gro\\xDF \\u2013 als Datei senden.");if(e==="datei"&&a>yr)throw new Error("Datei zu gro\\xDF f\\xFCr das Plugin (Grenze 64 MiB).");let o=!1;if(s&&a<=yr/4){let d=wr.default.deflate(i,{level:6});d.length<a-16&&(i=d,o=!0)}let h=String(n).replace(/\\\\/g,"/").split("/").pop().slice(0,200),l={art:e,name:h,groesse:a,typ:String(r).slice(0,120),zlib:o};e==="datei"&&!o&&(l.fid=gp(h,a,i));let c=N(JSON.stringify(l));if(c.length>Ui)throw new Error("Dateiname zu lang.");let f=this.nextTid++;return this.out.push(new Ua(f,e,h,r,a,c,this.sess,this.linkId,this.initiator,i,o)),f}_frames(e,n,r){return Cn(e.map(i=>[i,Ze]),n.pid,n.b,n.ri,this.fs,r,this._level(n),null,n.spitze||"leistung")}_level(e){return Math.max(-40,Math.min(0,this.levelDb+(e.level_db||0)))}_cap(e){let[n,r]=bt[e.ri],i=Math.floor(et*n/r),s=Mt(e.pid,e.b,e.ri,Math.floor(i*3/8))-Mt(e.pid,e.b,e.ri,Math.floor(i*2/8)),a=Math.max(1,Math.round(Math.max(this.frameS-.25,.5)/Math.max(s,.001)));return Math.floor(a*i/8)-4-dn-xt-pn-6*br}_budget(e){let n=this.batchS*(this.duplex?.75:1);return this.maxTxS&&(n=Math.min(n,this.maxTxS-this.leadS-e-.5)),Math.max(1,n)}_inLink(){return this.linkId!=null&&["verbunden","antwortet","verbindet"].includes(this.state)}_handle(e){let n=e.hdr||{};if("error"in e&&n.ptype===Ze){this._inLink()&&(this.rxFail++,this._peerActivity(e.t_end,0,!0),this.events.push(["link_rahmen",{ok:!1,fehler:e.error}]));return}if("test"in e&&this._inLink()){for(let[r,i]of Object.entries(e.test.frames)){let s=+r;s<0||s>=J.length||(this.meas[s]=[this.now(),i],(this.hist[s]=this.hist[s]||[]).push(Math.min(i.snr_db,35)),this.hist[s]=this.hist[s].slice(-3))}this._peerActivity(e.t_end,0,!0);return}if(!("error"in e)&&!("test"in e)&&e.ptype===Ze){this._onLink(e);return}super._handle(e)}_peerActivity(e,n,r){this.lastRx=Math.max(this.lastRx,e),this.expectEnd=Math.max(this.expectEnd,e+n),r&&this.state==="verbunden"&&(this.oweAck=!0)}_onLink(e){let n=e.payload;if(n[0]===84&&n[1]===76&&n[2]===1){this.warnedOld||(this.warnedOld=!0,this.events.push(["fehler",{error:"Rahmen einer Direktverbindung von Tropfen 3.5 empfangen \\u2013 beide Seiten brauchen Tropfen 3.6."}]));return}let r;try{r=cp(n)}catch{return}let i=r.kind;if(i===Tc){this._onConnect(r,e);return}if(!(!this.linkId||K(r.link_id)!==K(this.linkId))&&r.init!==this.initiator){if(e.snr_db!=null&&Number.isFinite(+e.snr_db)&&(this.lastSnr=+e.snr_db),i===Dc){this.state==="ruft"&&this._onReject(r);return}if(i===Ec){this._onAccept(r,e);return}if(!(i===_r&&!this.sess&&this.sessPre&&!this._finalFromConfirm(r))&&this.sess){if(!this.sess.check(r.signed,r.tag)){this.events.push(["fehler",{error:"Direktverbindung: Rahmen mit falscher Pr\\xFCfsumme ignoriert."}]);return}if(this.initiator&&this.confirmPending&&(i===Da||i===Yt)&&(this.confirmPending=!1),i===_r)this._peerActivity(e.t_end,r.rest_s,!1),this._onConfirm(r);else if(i===Da){if(this.peerMode={pid:e.pid,b:e.b,ri:e.ri,spitze:"leistung",level_db:0},this.state==="antwortet"){if(this.modeKex)return;this._setState("verbunden",this._connectedText())}this._onData(r,e)}else i===Yt?(this._peerActivity(e.t_end,r.rest_s,!1),this._onAck(Na(r.body))):i===Fc&&["verbunden","verbindet","antwortet"].includes(this.state)&&this._drop("Die Gegenstelle hat die Verbindung getrennt.")}}}_connectedText(){if(this.modeKex)return`Verbunden \\u2713 \\u2013 Schl\\xFCssel getauscht (${this.kemUsed?`X25519 + ML-KEM-${this.kemLvl||768}`:"X25519, ohne Post-Quanten-Schutz"}). Vergleichscode folgt \\u2013 vorlesen und vergleichen!`;let e=`Verbunden \\u2713 \\u2013 gleicher Schl\\xFCsselbund (${this.keys.name||this.keys.fingerprint})`;return this.keys.public&&(e+=" \\u2013 \\u26A0 Standard-Schl\\xFCssel: jeder mit Tropfen kann sich verbinden"),e+`. Ich sende mit ${Ai(this.txMode)}.`}_onReject(e){let n=e.body,r=n.length>=8?hn(n.slice(0,8)):"?",i=Na(n.slice(8)).grund,s={"kex-aus":" Dort ist \\u201ESchl\\xFCssel beim Verbinden tauschen\\u201C aus.","kex-gegenseite-aus":" Hier ist \\u201ESchl\\xFCssel beim Verbinden tauschen\\u201C aus."}[i]||"";!s&&!this.kex&&(s=" Hier ist \\u201ESchl\\xFCssel beim Verbinden tauschen\\u201C aus."),this._drop(`Abgelehnt: die Gegenstelle hat einen ANDEREN Schl\\xFCsselbund (ihre Kennung ${r}, meine ${this.keys.kennung}).${s} Entweder beide denselben Schl\\xFCsselbund w\\xE4hlen oder auf beiden Seiten den Schl\\xFCsseltausch erlauben.`)}_onConnect(e,n){let r=e.body;if(!this.accept||r.length<56||!e.init||this.state==="ruft"&&K(e.link_id)>=K(this.linkId||new Uint8Array(4).fill(255))||["verbunden","verbindet","antwortet"].includes(this.state)&&this.linkId&&K(e.link_id)===K(this.linkId))return;let i=r.slice(0,16),s=r.slice(16,24),a=r.slice(24,56),o=Na(r.slice(56)),h=this.keys.checkStatic(e.signed,e.tag),l=o.kex===!0,c;if(h&&!(this.keys.public&&this.kex&&l))c="psk";else if(this.kex&&l)c="kex";else{let p=l?"kex-aus":this.kex?"kex-gegenseite-aus":"anderer",_=this._frames([fn(Dc,0,e.link_id,this._seq(),E(this.keys.fp,Ii({grund:p})),0,null)],ge,this.leadS);this.later.push([n.t_end+e.rest_s+this.guardS,_,"Verbindung abgelehnt (anderer Schl\\xFCsselbund)"]),this._say(this.state,`Verbindungsversuch mit einem ANDEREN Schl\\xFCsselbund abgelehnt (Kennung der Gegenstelle ${hn(s)}, meine ${this.keys.kennung}).`+(l&&!this.kex?" Hier ist \\u201ESchl\\xFCssel beim Verbinden tauschen\\u201C aus.":""));return}let f,d,u;try{[f,d]=Ta(),u=Ea(f,a)}catch{return}["verbunden","verbindet","antwortet"].includes(this.state)&&this._cleanupTransfers(),this.later=this.later.filter(p=>!p[2].includes("trennen")),this._resetLink(),Object.assign(this,{linkId:e.link_id,initiator:!1,modus:c,nonceA:i,nonceB:Z(16),xPriv:f,xpubSelf:d,xpubPeer:a,dh:u,connectSigned:e.signed,peerKennung:s}),this.sessStufen=o.stufen in Ht?o.stufen:"frei",this.duplex=o.duplex===!0&&this.wantDuplex,c==="kex"&&(this.modeKex=!0,o.kem===!0&&fr&&(this.kemLvl=o.kem1024===!0?1024:768,[this.kemSk,this.ekSelf]=Sc(this.kemLvl)),this.nb=Z(16),this.commit=Aa(this.nb,this.xpubSelf,this.ekSelf));let g=(Array.isArray(o.probe)?o.probe:[]).filter(p=>un(p)&&p>=0&&p<J.length).slice(0,J.length);this.handshake={art:"annahme",tids:new Set(g),t_end:n.t_end,deadline:n.t_end+ir(g)+3},this._setState("antwortet","Verbindungsruf erkannt \\u2013 "+(c==="psk"?"Schl\\xFCsselbund passt \\u2713":"anderer Schl\\xFCsselbund: Schl\\xFCsseltausch")+", messe die Strecke \\u2026")}_sendAccept(e){let n=this._report(!0),r=Bc(this.sessStufen),i={bericht:n,probe:r,modus:this.modus,duplex:this.duplex,stufen:this.sessStufen,kem:this.ekSelf.length>0};this.modeKex&&(i.commit=K(this.commit));let s=E(this.nonceB,this.keys.fp,this.xpubSelf,Rc(i),this.ekSelf),a=rn(this.fs,0,null,r,this.levelDb),o=fn(Ec,0,this.linkId,this._seq(),s,a.length/this.fs,null),h=o.slice(0,o.length-xt);this.th1=dr(this.connectSigned,h);let l=new Re(ur(E(this.modus==="psk"?this.keys.root:new Uint8Array(0),this.dh),this.th1),!1);this.modeKex&&this.ekSelf.length?this.sessPre=l:this.sess=l;let c=cn([this._frames([E(h,l.tag(h))],ge,this.leadS),a]);this.send(c,"Verbindung annehmen + Probe"),this.tWait=e+c.length/this.fs+40,this._say("antwortet","Angenommen \\u2013 warte auf die Best\\xE4tigung \\u2026")}_onAccept(e,n){let r=e.body;if(this.state!=="ruft"||r.length<58)return;let i=r.slice(0,16),s=r.slice(16,24),a=r.slice(24,56),o,h,l;try{[o,h]=za(r,56),l=Ea(this.xPriv,a)}catch{return}let c=o.modus;if(!["psk","kex"].includes(c)||c==="kex"&&!this.kex||h.length&&(!gr(h.length)||!fr))return;h.length&&(this.kemLvl=gr(h.length));let f=dr(this.connectSigned,e.signed),d=new Re(ur(E(c==="psk"?this.keys.root:new Uint8Array(0),l),f),!0);if(!d.check(e.signed,e.tag))return;let u=d,g=new Uint8Array(0);if(c==="kex"){let _;try{if(_=kn(String(o.commit??"")),!/^([0-9a-fA-F]{2})*$/.test(String(o.commit??"")))throw 0}catch{return}if(_.length!==gc)return;if(h.length){let m;try{[m,g]=Mc(h)}catch{return}u=new Re(ur(E(d.root,m),dr(f,g)),!0)}this.modeKex=!0,this.kemUsed=h.length>0,this.commit=_,this.na=Z(16)}Object.assign(this,{sess:u,nonceB:i,peerKennung:s,modus:c,xpubPeer:a,ekPeer:h,confirmCt:g}),this.duplex=o.duplex===!0&&this.wantDuplex,this.sessStufen=this.stufen,this._adopt(o.bericht);let p=(Array.isArray(o.probe)?o.probe:[]).filter(_=>un(_)&&_>=0&&_<J.length);this.meas={},this.hist={},this.handshake={art:"bestaetigung",tids:new Set(p),t_end:n.t_end,deadline:n.t_end+ir(p)+3},this._setState("verbindet","Gegenstelle hat angenommen \\u2713 \\u2013 "+(c==="kex"?"Schl\\xFCsseltausch, ":"")+"messe die R\\xFCckrichtung \\u2026")}_finalFromConfirm(e){let n,r;try{[,n]=za(e.body,0),r=Ac(this.kemSk,n)}catch{return!1}let i=new Re(ur(E(this.sessPre.root,r),dr(this.th1,n)),!1);return i.check(e.signed,e.tag)?(this.sess=i,this.kemUsed=!0,!0):!1}_onConfirm(e){if(this.state==="verbunden"){this.oweAck=!0;return}if(this.state!=="antwortet")return;let n;try{[n]=za(e.body,0)}catch{return}if(this.modeKex){let r=String(n.na??""),i=/^[0-9a-fA-F]{32}$/.test(r)?kn(r):new Uint8Array(0);if(i.length!==16){this._drop("Schl\\xFCsseltausch: die Best\\xE4tigung ist unvollst\\xE4ndig.");return}this.na=i}this._adopt(n.bericht),this._setState("verbunden",this._connectedText()),this.oweAck=!0,this.modeKex&&this._makeSas()}_makeSas(){this.sas=_c(this.sess.root,this.na,this.nb),this.bund=mc(this.sess.root,this.na,this.nb),this.events.push(["link_sas",{code:this.sas,pq:this.kemUsed,kem:this.kemLvl||768,bund:this.bund,kennung:hn(this.peerKennung||new Uint8Array(8))}])}_onData(e,n){let r;try{r=dp(e.body)}catch(o){this.events.push(["fehler",{error:"Direktverbindung: "+o.message}]);return}this.rxOk++,this._peerActivity(n.t_end,e.rest_s,!0);let i=r.batch;if(i>this.lastDataBatch&&(this.lastDataBatch=i,this.okTurns++,this.okTurns>=3&&this.ctrlRobust>0&&(this.ctrlRobust--,this.okTurns=0)),i>this.peerBatch&&(this.peerBatchEnds.set(i,Math.max(this.peerBatchEnds.get(i)||0,n.t_end+e.rest_s)),this.peerBatchEnds.size>64&&this.peerBatchEnds.delete(Math.min(...this.peerBatchEnds.keys()))),this.doneIn.has(r.tid))return;let s=this.inc.get(r.tid);if(s){if(s.lay.total!==r.total||s.lay.metaLen!==r.meta_len||(s.flags&~zi)!==(r.flags&~zi))return}else{if(this.inc.size>=rp)return;try{s=new Pa(this,r.tid,r.total,r.meta_len,r.flags)}catch(o){this.events.push(["fehler",{error:"Direktverbindung: "+o.message}]);return}this.inc.set(r.tid,s)}if(s.state===pe&&s.add(r.runs,r.payload,this.sess,this.linkId,!this.initiator),s.state===ue){this._finishIn(s,ue);return}let a=s.meta||{};this.events.push(["link_fortschritt",{richtung:"ein",tid:s.tid,fertig:s.count,gesamt:s.n,datei:!!(r.flags&Ie),name:String(a.name||"").slice(0,200),groesse:s.lay.content}]),s.complete&&this._deliver(s)}_finishIn(e,n){for(this.inc.delete(e.tid),this.doneIn.set(e.tid,[n,e.grund]);this.doneIn.size>32;)this.doneIn.delete(this.doneIn.keys().next().value);if(n===ue){let r=(e.meta||{}).name||(e.flags&Ie?"Datei":"Nachricht");this.events.push(["fehler",{error:`Empfang von \\u201E${String(r).slice(0,80)}\\u201C abgebrochen: ${e.grund}.`}])}}_deliver(e){let n=e.meta,r;try{if(r=e.mem,n.zlib&&(r=wr.default.inflate(r),r.length>yr))throw new Error("entpackt zu gro\\xDF");if(r.length!==n.groesse)throw new Error("Gr\\xF6\\xDFe passt nicht")}catch(i){e.fail(`nicht gespeichert (${i.message})`),this._finishIn(e,ue);return}if(this._finishIn(e,Nc),n.art==="text"){this.events.push(["link_text",{text:hp.decode(r),tid:e.tid}]);return}this.events.push(["link_datei",{data:r,name:String(n.name||"datei.bin").slice(0,200),typ:String(n.typ||"").slice(0,120),groesse:n.groesse,tid:e.tid}])}_onAck(e){let n=e.batch,r=null;this.duplex&&(r=un(n)&&n>=0&&n<=this.batchOut?n:0,r>this.ackedBatch&&(this.ackedBatch=r,this.retries=0));let i=new Set;for(let h of Array.isArray(e.acks)?e.acks.slice(0,64):[]){let l,c,f,d,u,g,p;try{if(!Array.isArray(h)||(l=de(h[0],0,2**32),c=de(h[1]),f=h[2],d=de(h[3]),u=de(h[4],0,2),g=h.length>5?de(h[5]):2**62,!Array.isArray(f)))throw 0;p=[];for(let m of f.slice(0,Ia)){let b=de(m[0]),y=de(m[1],1);if(p.length&&b<p[p.length-1][0]+p[p.length-1][1])throw 0;p.push([b,y])}}catch{continue}let _=this.out.find(m=>m.tid===l);if(_)if(i.add(l),u===Nc)_.done=!0;else if(u===ue){let m=h.length>6?String(h[6]).slice(0,200):"abgelehnt";_.failed=m,_.done=!0,this.events.push(["fehler",{error:`Die Gegenstelle hat \\u201E${_.name||"die Nachricht"}\\u201C nicht angenommen: ${m}.`}])}else _.onAck(c,p,d,g,r)}for(let h of this.out)!i.has(h.tid)&&!h.done&&h.lost(r),this.events.push(["link_fortschritt",{richtung:"aus",tid:h.tid,fertig:h.done?h.n:h.have,gesamt:h.n,name:h.name,art:h.art,groesse:h.size}]),h.done&&h.failed==null&&this.events.push(["link_gesendet",{tid:h.tid,art:h.art,name:h.name,groesse:h.size}]);this.out=this.out.filter(h=>!h.done),this.duplex||(this.waiting=!1,this.retries=0);let s=e.abbruch;for(let h of Array.isArray(s)?s.slice(0,16):[]){let l=un(h)?this.inc.get(h):null;l&&(l.fail("vom Absender abgebrochen"),this._finishIn(l,ue))}if(e.empf!=null&&(this._adopt(e.empf),this.testSent)){this.testSent=!1;let h={};for(let[l,c]of Object.entries(this.hist))c.length&&J[+l]&&J[+l][1]===0&&(h[J[+l][0]]=Math.round(c[c.length-1]*10)/10);this.events.push(["link_test",{senden:{...this.txMode},kbps:Vt(this.txMode),stufe:mr(this.txMode,this.sessStufen),empfangen_snr:h,hand:this.txFix!=null}])}e.test===!0&&!this.peerTest&&(this.peerTest=!0,this.oweAck=!0,this._say("verbunden","Die Gegenstelle hat einen Qualit\\xE4tstest angefordert \\u2013 meine Proben gehen mit der Quittung zur\\xFCck."));let a=e.dx;if(typeof a=="boolean"){let h=a&&this.wantDuplex;h!==this.duplex?this._setDuplex(h,h?"Vollduplex an \\u2013 beide senden und h\\xF6ren gleichzeitig.":"Vollduplex aus \\u2013 ab jetzt wieder abwechselnd."):this.wantDuplex&&!a&&!this.dxSaid&&(this.dxSaid=!0,this._say("verbunden","Vollduplex: bei der Gegenstelle ist es aus \\u2013 es wird weiter abwechselnd gesendet."))}let o=e.nack;if(un(o)&&o>0&&(o>this.ctrlRobust&&this.ctrlRobust<Ni.length-1&&(this.ctrlRobust=Math.min(Ni.length-1,Math.max(this.ctrlRobust+1,Math.min(o,2)))),this.okTurns=0),this.modeKex&&this.initiator&&this.sas==null&&"nb"in e){let h=String(e.nb),l=/^[0-9a-fA-F]{32}$/.test(h)?kn(h):new Uint8Array(0);if(l.length!==16||K(Aa(l,this.xpubPeer,this.ekPeer))!==K(this.commit)){this._drop("\\u26A0 Schl\\xFCsseltausch: die Festlegung der Gegenstelle passt nicht \\u2013 m\\xF6glicher Angriff in der Mitte. Verbindung getrennt.");return}this.nb=l,this._makeSas()}}_adopt(e){let n=e&&typeof e=="object"?jc(e):null;if(!n)return;if(this.txFix){let[s,a,o]=this.txFix;n={...n,pid:s,b:a,ri:o}}else this.txCr!=null&&(n=Ra(n,this.txCr));let r=Math.max(-40,Math.min(0,(this.txMode.level_db||0)+n.level_db)),i={...this.txMode};this.txMode={...n,level_db:r},(i.pid!==n.pid||i.b!==n.b||i.ri!==n.ri||i.spitze!==n.spitze)&&this.events.push(["link_tempo",{senden:{...this.txMode},kbps:Vt(this.txMode),vorher:i,stufe:mr(this.txMode,this.sessStufen)}])}_fluct(){let e=0;for(let n of Object.values(this.hist))n.length>=2&&(e=Math.max(e,n[n.length-1]-Math.min(...n)-.5));return Math.min(4,Math.max(0,e))}_report(e){let n=this.now();if(e){if(Object.keys(this.meas).length){let h={};for(let[l,[,c]]of Object.entries(this.meas))h[l]=c;this.peerSlopes={};for(let l of[0,1,2])this.peerSlopes[l]=mi({frames:h},l)}}else this.rxFail?this.margin=Math.min(op,this.margin+1.5):this.rxOk&&(this.margin=Math.max(zc,this.margin-1));let r=Object.values(this.meas).map(h=>h[0]),i=r.length?Math.max(...r):0,s=Object.values(this.hist).some(h=>h.length>=2&&h[h.length-1]<h[h.length-2]-3),a={};for(let[h,[l,c]]of Object.entries(this.meas))n-l<60&&(e||c.level_db===0)&&(!s||l>=i-5)&&(a[h]=c);let o=null;if(Object.keys(a).length){let l=bi({frames:a,clipped:0,fs:this.fs},this.margin,this.peerSlopes,this._fluct(),this._allowed()).best;l&&(o={pid:l.pid,b:l.b,ri:l.ri,spitze:l.spitze,level_db:l.level_db,kbps:Math.round(l.kbps*100)/100,reserve:Math.round(l.reserve*10)/10})}if(!e&&this.rxFail&&this.peerMode){let h=Oc(this.peerMode,this.rxOk?1:2,this.sessStufen);(!o||Vt(o)>Vt(h))&&(o={...h,level_db:0})}if(!o&&e&&(o={...ge}),!e){let h={};for(let[l,c]of Object.entries(this.meas))J[+l][1]===0&&(h[l]=c);this.meas=h}if(this.rxOk=this.rxFail=0,this.rxFix){let[h,l,c]=this.rxFix;o={pid:h,b:l,ri:c,spitze:(o||{}).spitze||"leistung",level_db:(o||{}).level_db||0,hand:!0}}else this.rxCr!=null&&o&&(o=Ra(o,this.rxCr));return o&&(o.margin=Math.round(this.margin*10)/10),o}step(){for(let r of this.rx.poll())this._handle(r);let e=this.now();this._tick(e),this.sender&&this.sender.tick(e),this.autoReply&&this._responderTick(e);let n=this.events;return this.events=[],n}_tick(e){let n=this.channelBusy()&&!this.duplexActive;if(this.later.length&&!n){let i=this.later.filter(s=>s[0]<=e);this.later=this.later.filter(s=>s[0]>e);for(let[,s,a]of i)this.send(s,a)}if(this.state==="ruft"){e>(this.tConnect||0)&&!n&&(this.connectTries>=3?this._drop("Die Gegenstelle antwortet nicht (dort Live-Funk mit Empfang an? Lautst\\xE4rke, Kabel, Discord-Einstellungen?)."):this.connect());return}let r=this.handshake;if(r){if(([...r.tids].every(s=>s in this.meas)&&e>=this.lastRx+this.guardS||e>r.deadline)&&!n&&e>=r.t_end+this.guardS)if(this.handshake=null,r.art==="annahme")this._sendAccept(e);else{let s=this._report(!0),a={bericht:s};this.modeKex&&(a.na=K(this.na)),this.confirmBody=E(Rc(a),this.confirmCt),this.confirmPending=!0,this.confirmTries=0;let o={};for(let[h,l]of Object.entries(this.meas))J[+h][1]===0&&(o[h]=l);this.meas=o,this._setState("verbunden",this._connectedText()),this._turn(e,[])}return}if(this.state==="antwortet"){n&&this.tWait!=null?this.tWait=Math.max(this.tWait,e+3):this.tWait!=null&&e>this.tWait&&this._drop("Die Gegenstelle hat die Verbindung nicht best\\xE4tigt.");return}if(this.state==="verbunden"){if(this.duplex){this._tickDuplex(e);return}if(n){this.waiting&&this.tWait!=null&&(this.tWait=Math.max(this.tWait,e+3)),this.confirmPending&&this.tConfirm!=null&&(this.tConfirm=Math.max(this.tConfirm,e+3));return}if(this.oweAck){e>=Math.max(this.expectEnd,this.lastRx)+this.guardS&&(this.waiting&&this._requeue(1),this._turn(e,[[Yt,null]]));return}if(this.waiting){if(this.tWait!=null&&e>this.tWait+this.jitter*5*(this.retries+1)){if(this.retries++,this.retries>5){this._drop("Verbindung verloren (keine Quittung mehr).");return}this._requeue(this.retries===1?0:this.retries===2?1:2),this.testReq=!0,this._say("verbunden",`Keine Quittung \\u2013 ${this.retries===1?"wiederhole":"sende robuster"} (${Ai(this.txMode)}) mit Qualit\\xE4tstest, Versuch ${this.retries} von 5.`),this._turn(e,[[Yt,null]])}return}if(this.confirmPending&&this.tConfirm!=null&&e>this.tConfirm){if(this.confirmTries++,this.confirmTries>4){this._drop("Die Gegenstelle best\\xE4tigt die Verbindung nicht (keine Antwort mehr).");return}this._turn(e,[]);return}if(this.testReq||this.peerTest){e>=Math.max(this.lastRx,this.txEnd)+this.guardS+(this.initiator?.1:.8)+this.jitter&&this._turn(e,[[Yt,null]]);return}if(this.out.some(i=>i.canSend())){let i=this.guardS+(this.initiator?.1:1.2)+this.jitter;e>=Math.max(this.lastRx,this.txEnd)+i&&this._turn(e,[])}}}_tickDuplex(e){if(e<this.txEnd-.3)return;if(this.batchOut>this.ackedBatch){let o=this.batchEnds.get(this.ackedBatch+1);if(o!=null&&e>o+this.batchS+this.guardS+12+this.jitter*4){if(this.retries++,this.retries>6){this._drop("Verbindung verloren (keine Quittung mehr).");return}for(let h of this.out)h.lost();this.ackedBatch=this.batchOut,this._stepTx(this.retries===1?0:this.retries===2?1:2),this.testReq=!0}}let n=this.oweAck&&e>=this.expectEnd+.3,r=this.batchOut-this.ackedBatch<lp,i=r&&this.out.some(o=>o.canSend()),s=this.confirmPending&&this.tConfirm!=null&&e>this.tConfirm;if(s&&(this.confirmTries++,this.confirmTries>4)){this._drop("Die Gegenstelle best\\xE4tigt die Verbindung nicht (keine Antwort mehr).");return}let a=this.testReq||this.peerTest;(n||i||s||a)&&this._turn(e,n||a?[[Yt,null]]:[],r)}_stepTx(e){if(this.txFix||e<=0)return;let n={...this.txMode};if(this.txMode=Oc(this.txMode,e,this.sessStufen),this.txCr!=null&&this.txMode.ri!==this.txCr){let r=Ra(this.txMode,this.txCr);Vt(r)<Vt(n)&&(this.txMode=r)}(n.pid!==this.txMode.pid||n.b!==this.txMode.b||n.ri!==this.txMode.ri)&&this.events.push(["link_tempo",{senden:{...this.txMode},kbps:Vt(this.txMode),vorher:n,stufe:mr(this.txMode,this.sessStufen)}])}_requeue(e){for(let n of this.out)n.lost();this._stepTx(e),this.waiting=!1}_ackBody(){let e=[];for(let i of this.inc.values()){let[s,a,o]=i.report();e.push([i.tid,s,a,i.count,pe,o])}for(let[i,[s,a]]of[...this.doneIn].slice(-16))e.push([i,0,[],0,s,0,...s===ue?[a]:[]]);let n=[...this.peerBatchEnds].filter(([,i])=>i<=this.now()+.5).map(([i])=>i);n.length&&(this.peerBatch=Math.max(this.peerBatch,...n));for(let i of[...this.peerBatchEnds.keys()])i<=this.peerBatch&&this.peerBatchEnds.delete(i);let r={acks:e,batch:this.peerBatch,empf:this._report(!1)};return this.testReq&&(r.test=!0),r.dx=!!this.wantDuplex,this.retries&&(r.nack=this.retries),this.aborted.length&&(r.abbruch=[...this.aborted]),this.modeKex&&!this.initiator&&this.nb&&(r.nb=K(this.nb)),Ii(r)}_turn(e,n,r=!0){this.confirmPending&&!n.some(([x])=>x===_r)&&(n=[[_r,this.confirmBody],...n]);let i=this.testReq||this.peerTest;i&&!n.some(([x])=>x===Yt)&&(n=[...n,[Yt,null]]);let s=this._ctrlMode(),a=n.map(([x,w])=>[x,x===Yt?this._ackBody():w]),o=a.map(([,x])=>Mt(s.pid,s.b,s.ri,dn+x.length+xt)),h={...this.txMode},l=[],c=[],f=this.batchOut+1;if(r&&this.out.some(x=>x.canSend())){let x=Math.max(gt,this._cap(h)),w=Math.max(1,Math.floor(x/gt));c=[xr[h.pid]];let v=Mi(this.sessStufen).filter(M=>M!==h.pid);v.length&&f%3===0&&c.push(xr[v[Math.floor(f/3)%v.length]]);let T=ir(c)+.1*c.length,S=this._budget(o.reduce((M,I)=>M+I,0)+T),F=Mt(h.pid,h.b,h.ri,dn+pn+6*br+w*gt+xt),B=0,z=[...this.out].sort((M,I)=>(M.art!=="text")-(I.art!=="text")||M.remaining()-I.remaining());for(let M of z){for(;M.canSend()&&(!l.length||B+F<=S);){let I=M.take(w),A=Ba(I);if(A.length>br){let $=new Set;for(let[L,P]of A.slice(0,br))for(let O=L;O<L+P;O++)$.add(O);for(let L of I)$.has(L)||M.retx.add(L);I=[...$].sort((L,P)=>L-P),A=Ba(I)}let k=E(...I.map($=>M.seg($))),D=(M.art==="datei"?Ie:0)|(M.comp?$a:0),R=up(M.tid,D,M.lay.total,M.lay.metaLen,f,A,k),C=Mt(h.pid,h.b,h.ri,dn+R.length+xt);l.push([M,I,R,C]),B+=C;for(let $ of I)M.inflight.set($,f)}if(l.length&&B+F>S)break}(!l.length||B<3&&this.batchOut>=2)&&(c=[])}i&&(c=this._testProbes());let d=null;if(l.length){let x=l.map(v=>v[3]),w=l.map(([,,v],T)=>(T===l.length-1&&(v=Uint8Array.from(v),v[4]|=zi),fn(Da,this._flags(),this.linkId,this._seq(),v,x.slice(T+1).reduce((S,F)=>S+F,0)+.1,S=>this.sess.tag(S))));d=this._frames(w,h,0)}let u=c.length?rn(this.fs,0,null,c,this._level(h)):null,g=((u?u.length:0)+(d?d.length:0))/this.fs,p=a.map(([x,w],v)=>fn(x,this._flags(),this.linkId,this._seq(),w,g+o.slice(v+1).reduce((T,S)=>T+S,0),T=>this.sess.tag(T))),_=[];if(p.length&&_.push(this._frames(p,s,this.leadS)),u&&_.push(_.length?u:cn([this._leadOnly(),u])),d&&_.push(_.length?d:cn([this._leadOnly(),d])),!_.length)return;let m=cn(_),b=[];p.length&&b.push(a.map(([x])=>Uc[x]).join(" + ")),l.length&&b.push(`${l.reduce((x,w)=>x+w[1].length,0)} Segmente mit ${Ai(h)}`+(c.length?" + Probe":"")),i&&!l.length&&b.push("Qualit\\xE4tstest-Proben"),this.send(m,"Direktverbindung: "+b.join(", "));let y=this.txEnd;if(i&&(this.testReq&&(this.testSent=!0),this.testReq=this.peerTest=!1),this.jitter=Math.random()*.4,a.some(([x])=>x===Yt)&&(this.oweAck=!1,this.expectEnd=0),a.some(([x])=>x===_r)&&(this.tConfirm=y+this.guardS+10+Math.random()*3),l.length){this.batchOut=f,this.batchEnds.set(f,y);for(let x of[...this.batchEnds.keys()])x<f-8&&this.batchEnds.delete(x);this.duplex||(this.waiting=!0,this.tWait=y+this.guardS+6+Math.random()*1.5)}}_leadOnly(){let e=this.fs,n=this._level(this.txMode);if(this.leadS<=0)return new Float64Array(Math.floor(.02*e));let r=It(0),i=On(e,Math.floor((r.klo+r.khi)/2)*r.df,Rn/Math.SQRT2*10**(n/20)*.7,this.leadS);return cn([new Float64Array(Math.floor(.05*e)),i])}};var mp=.15,bp=.15,wp=20,Pi=class{constructor(e){this.post=e,this.eng=null,this.kr=null,this.krs=[]}ev(e,n){this.post(["ev",e,n])}start(e){this.kr=e.kr,this.krs=e.krs||[e.kr];let n=new lr(e.kr,!!e.public);return this.eng=new Bi(e.fs,n,{kex:!!e.kex,duplex:!!e.duplex,stufen:e.stufen||"chat",leadS:e.leadS??.5,levelDb:e.levelDb??0,txFix:e.txFix??"auto",rxFix:e.rxFix??"auto",txCr:e.txCr??"auto",rxCr:e.rxCr??"auto"}),this.eng.autoReply=!0,this.fs=e.fs,this.txBusyUntil=0,this.busySince=0,this.waiting=!1,this.lastLevel=0,this.stage=e.stage||3,this.ev("log",`Live bereit \\u2013 Schl\\xFCsselbund \\u201E${e.kr.name||"?"}\\u201C, Kennung ${n.kennung}, ${e.fs} Hz.`),{kennung:n.kennung}}stop(){this.eng&&this.eng.connected&&this.eng.disconnect(),this.eng=null}setKeyring(e,n){this.kr=e,this.eng.setKeys(new lr(e,!!n))}setOptions(e){this.eng.setOptions(e)}audio(e){let n=this.eng;if(!n)return;n.feed(e);for(let[i,s]of n.step())this._event(i,s);let r=n.now();if(r-this.lastLevel>.25){this.lastLevel=r;let i={db:n.rx.levelDb(),status:n.status()};Qt.seq!==this.constSeq&&Qt.pts&&(this.constSeq=Qt.seq,i.konst={b:Qt.b,pts:Array.from(Qt.pts)}),this.ev("pegel",i)}for(;n.tx.length;){if(!n.duplexActive&&n.channelBusy()&&r<this.busySince+wp){this.waiting||(this.ev("log","Kanal belegt \\u2013 warte mit dem Senden."),this.waiting=!0);break}this.waiting=!1;let[i,s]=n.tx.shift(),a=n.rx.total,o=Math.max(a,this.txBusyUntil);this.txBusyUntil=o+i.length+Math.floor((mp+bp)*this.fs),n.duplexActive||n.rx.mute((this.txBusyUntil-a)/this.fs+.5);let h=Float32Array.from(i);this.post(["tx",h,s],[h.buffer])}(!n.tx.length||!n.channelBusy())&&(this.busySince=r)}async _event(e,n){if(e==="sitzung"){try{if(n.itype===xa){let r=await this._tryKeys(i=>Ur(n.payload,i));this.ev("funk_datei",{name:r.name,data:r.data,size:r.size,kr:r.krName})}else{let r=n.itype===ba?Cr(n.payload):new TextDecoder().decode(n.payload),i=await this._tryKeys(s=>Fn(r,s,n.itype===wa));this.ev("funk_text",{text:i.plain,stage:i.stage,kr:i.krName})}}catch(r){this.ev("log","Live-Funk-Nachricht empfangen, aber kein Schl\\xFCsselbund passt ("+r.message+").")}return}if(e==="nachricht"&&(n.ptype===ws||n.ptype===xs)){try{let r=n.ptype===ws?Cr(n.payload):new TextDecoder().decode(n.payload),i=await this._tryKeys(s=>Fn(r,s,n.ptype===xs));this.ev("funk_text",{text:i.plain,stage:i.stage,kr:i.krName})}catch{}return}if(e==="test"||e==="steuer"||e==="sitzung_teil"||e==="link_rahmen"){e==="sitzung_teil"&&this.ev("log",n);return}if(e==="fehler"){let r=n&&(n.error||n);if(n&&n.hdr&&!this.eng.connected)return;this.ev("log","\\u26A0 "+r);return}this.ev(e,n)}async _tryKeys(e){let n=null;for(let r of[this.kr,...this.krs.filter(i=>i!==this.kr&&i.id!==this.kr.id)])try{let i=await e(r);return i.krName=r.name,i}catch(i){if(n=i,i.kind!=="auth")break}throw n||new Error("kein Schl\\xFCsselbund")}connect(){this.eng.connect()}disconnect(){this.eng.disconnect()}test(){return this.eng.requestTest()}sendText(e){return this.eng.connected?{tid:this.eng.sendText(e),via:"link"}:null}sendFile(e,n){return this.eng.connected?{tid:this.eng.sendFile(e,n,"",!0),via:"link"}:null}async broadcast(e,n){let r=await En(e,this.kr,n),[i,s]=n>=2?[ts(r),ba]:[new TextEncoder().encode(r),wa];return this.eng.startSender(new rr(this.eng,i,s,{mode:[0,2,0,"leistung"],probe:!0,extraPct:15,frameS:8})),{via:"funk",bytes:i.length}}async broadcastFile(e,n,r){let i=await Br(n,e,Math.max(2,r),this.kr);if(i.length>4<<20)throw new Error("Datei zu gro\\xDF f\\xFCr Live-Funk (Grenze 4 MiB).");return this.eng.startSender(new rr(this.eng,i,xa,{mode:[0,2,0,"leistung"],probe:!0,extraPct:15,frameS:8})),{via:"funk",bytes:i.length}}cancelBroadcast(){this.eng.sender&&this.eng.sender.cancel()}};var Za=mn(nn(),1);var Hc="tropfen-sync",Yc=1;var ja={t:3,m:64*1024,p:1},xp=8<<20,yp=new Set(["erstellt","pruefsumme","herkunft","name"]),dt=class extends Error{constructor(e,n="sync"){super(e),this.kind=n}};function _e(t){if(t==null)return"null";if(t===!0)return"true";if(t===!1)return"false";if(typeof t=="number"){if(!Number.isFinite(t))throw new dt("Sync: ung\\xFCltige Zahl.");return String(t)}return typeof t=="string"?JSON.stringify(t):Array.isArray(t)?"["+t.map(_e).join(",")+"]":"{"+Object.keys(t).sort().map(e=>JSON.stringify(e)+":"+_e(t[e])).join(",")+"}"}var Ki=t=>N(_e(t));function gn(t){let e="";for(let n=0;n<t.length;n+=32768)e+=String.fromCharCode.apply(null,t.subarray(n,n+32768));return btoa(e)}function _n(t,e){let n;try{if(typeof t!="string"||!/^[A-Za-z0-9+/]*={0,2}$/.test(t))throw 0;n=atob(t)}catch{throw new dt("Sync-Datei besch\\xE4digt (Base64).")}let r=new Uint8Array(n.length);for(let i=0;i<n.length;i++)r[i]=n.charCodeAt(i);if(e!=null&&r.length!==e)throw new dt("Sync-Datei besch\\xE4digt (L\\xE4nge).");return r}function Vc(t,e,n,r,i){if(!t)throw new dt("Bitte ein Sync-Passwort angeben (auf allen Ger\\xE4ten dasselbe).","input");return Sn(N(t.normalize("NFKC")),e,n,r,i,32)}function Ha(t,e,n={}){let r=n.salt||Z(16),i=n.nonce||Z(24),s=n.t||ja.t,a=n.m||ja.m,o=n.p||ja.p,h={format:Hc,v:Yc,kdf:"argon2id",t:s,m:a,p:o,salt:gn(r)},l=vt(Za.default.deflate(Ki(t),{level:9}),Ki(h),i,Vc(e,r,s,a,o));return N(_e({...h,nonce:gn(i),ct:gn(l)})+`\n`)}function Xc(t,e){if(t.length>xp)throw new dt("Sync-Datei ist zu gro\\xDF.");let n;try{n=JSON.parse(Rt(t).replace(/^\uFEFF/,""))}catch{throw new dt("Das ist keine Tropfen-Sync-Datei.","input")}if(!n||typeof n!="object"||n.format!==Hc)throw new dt("Das ist keine Tropfen-Sync-Datei.","input");if(n.v!==Yc||n.kdf!=="argon2id")throw new dt(`Sync-Datei-Version ${n.v} wird nicht unterst\\xFCtzt \\u2013 Tropfen aktualisieren.`);let{t:r,m:i,p:s}=n,a=u=>Number.isInteger(u);if(!(a(r)&&a(i)&&a(s)&&r>=1&&r<=10&&i>=8192&&i<=1<<20&&s>=1&&s<=8))throw new dt("Sync-Datei: ung\\xFCltige Schl\\xFCssel-Parameter.");let o={format:n.format,v:n.v,kdf:n.kdf,t:r,m:i,p:s,salt:n.salt},h=_n(n.salt,16),l=_n(n.nonce,24),c=_n(n.ct),f=kt(c,Ki(o),l,Vc(e,h,r,i,s));if(!f)throw new dt("Falsches Sync-Passwort (oder die Sync-Datei wurde ver\\xE4ndert).","key");let d;try{d=JSON.parse(Rt(Za.default.inflate(f)))}catch{throw new dt("Sync-Inhalt besch\\xE4digt.")}return kp(d)}function kr(t){let e=String(t||"").replace(/[\\x00-\\x1f\\x7f]/g,"").trim().replace(/\\s+/g," ");if(e=Array.from(e).slice(0,60).join(""),!e)throw new dt("Bitte einen Namen angeben.","input");return e}var Gc=t=>"bund:"+K(mt(N(kr(t).toLowerCase()))).slice(0,16);function qa(t){let e={};for(let n of Object.keys(t))yp.has(n)||(e[n]=t[n]);return K(mt(Ki(e))).slice(0,16)}function vp(t){try{return Ue(JSON.stringify(t)),!0}catch{return!1}}function kp(t){if(!t||typeof t!="object"||!t.items||typeof t.items!="object")throw new dt("Sync-Inhalt ung\\xFCltig.");let e={};for(let[n,r]of Object.entries(t.items))if(!(!r||r.k!=="bund"||!Number.isInteger(r.t)||typeof r.dev!="string"||typeof r.name!="string")){if(r.del===!0){e[n]={k:"bund",name:r.name,t:r.t,dev:r.dev,del:!0};continue}vp(r.bund)&&(e[n]={k:"bund",name:r.name,bund:r.bund,t:r.t,dev:r.dev,del:!1})}return{items:e}}var Sp=(t,e)=>t.t!==e.t?t.t>e.t:t.dev>e.dev;function Wc(...t){let e={};for(let n of t)for(let[r,i]of Object.entries(n.items))(!e[r]||Sp(i,e[r]))&&(e[r]=i);return{items:e}}function Ya(){return{dev:K(Z(8)),known:{}}}function Qc(t){if(t._bund&&t._bundFp===t.fingerabdruck)return{...t._bund,name:kr(t.name)};let e=JSON.parse(Tn({...t,name:kr(t.name)}));return delete e.pruefsumme,e}function Va(t,e,n=Date.now()){let r={},i=new Set;for(let s of t){let a;try{a=kr(s.name)}catch{continue}let o=Qc(s),h=Gc(a),l=qa(o),c=e.known[h];i.add(h),r[h]=c&&c.h===l&&!c.del?{k:"bund",name:a,bund:o,t:c.t,dev:c.dev,del:!1}:{k:"bund",name:a,bund:o,t:n,dev:e.dev,del:!1}}for(let[s,a]of Object.entries(e.known))i.has(s)||(r[s]=a.del?{k:"bund",name:a.name||"?",t:a.t,dev:a.dev,del:!0}:{k:"bund",name:a.name||"?",t:n,dev:e.dev,del:!0});return{items:r}}function Xa(t,e,n,r=()=>K(Z(6))){let i=new Map;for(let o of e)try{i.set(Gc(o.name),o)}catch{}let s={neu:0,geaendert:0,geloescht:0},a=e.slice();for(let[o,h]of Object.entries(t.items)){let l=i.get(o);if(h.del){l&&(a=a.filter(d=>d!==l),s.geloescht++),n.known[o]={t:h.t,dev:h.dev,h:null,name:h.name,del:!0};continue}let c={...h.bund,name:kr(h.name)},f=qa(c);if(!(l&&qa(Qc(l))===f&&l.name===c.name)){let d=Ue(JSON.stringify(c),c.name);delete d.warn,d.id=l?l.id:r(),d._bund=c,d._bundFp=d.fingerabdruck,a=l?a.map(u=>u===l?d:u):a.concat(d),s[l?"geaendert":"neu"]++}n.known[o]={t:h.t,dev:h.dev,h:f,name:h.name,del:!1}}return{keyrings:a,stats:s}}function Jc(t,e){return _e(t)===_e(e)}var Ga=mn(nn(),1);function tf(t){let e=Be(E(N("Tropfen/suche|"),re(Pt(t.s1_master),Pt(t.s2_master),Pt(t.s3_master),N(t.s3_zusatzschluessel||""))));return ct(e,N("Tropfen/suche"),N("v1|"+t.id),32)}var ef=t=>N("Tropfen/suche/v1|"+t.id);function nf(t,e){let n=Z(24),r=Ga.default.deflate(N(JSON.stringify(e)));return{v:1,n:gn(n),c:gn(vt(r,ef(t),n,tf(t)))}}function rf(t,e){try{if(!e||e.v!==1)return null;let n=kt(_n(e.c),ef(t),_n(e.n,24),tf(t));if(!n)return null;let r=JSON.parse(Rt(Ga.default.inflate(n)));return Array.isArray(r)?r.filter(i=>Array.isArray(i)&&i.length===4&&typeof i[3]=="string"):null}catch{return null}}var Sr=mn(nn(),1);var Tp="https://chaosmax4-hash.github.io/tropfen/#qr1=",sf="#qr1=";var Wa=[3,64*1024,1],yt=class extends Error{constructor(e,n="qr"){super(e),this.kind=n}};function $i(t){let e="";for(let n=0;n<t.length;n+=32768)e+=String.fromCharCode.apply(null,t.subarray(n,n+32768));return btoa(e).replace(/\\+/g,"-").replace(/\\//g,"_").replace(/=+$/,"")}function ji(t){t=String(t).replace(/\\s+/g,"").replace(/-/g,"+").replace(/_/g,"/"),t+="=".repeat((4-t.length%4)%4);let e=atob(t),n=new Uint8Array(e.length);for(let r=0;r<e.length;r++)n[r]=e.charCodeAt(r);return n}var af=t=>N(_e(t));var Ep=t=>(t||"").normalize("NFKC").toUpperCase().replace(/[^\\p{L}\\p{N}]/gu,"");function of(t,e){let n=Ep(t);if(n.length<6)throw new yt("Bitte den Code zum QR eingeben (8 Zeichen).","code");return Sn(N(n.replace(/[^\\x00-\\x7f]/g,"")),e,Wa[0],Wa[1],Wa[2],32)}var Fp=t=>K(Z(t));function lf(t,e=15,n="",r=Date.now()/1e3){e=Math.max(1,Math.min(1440,e));let i=Fp(12),s=Math.floor(r+e*60),a;if(n){let o=Z(16),h=Z(24),l=vt(Sr.default.deflate(af(t),{level:9}),N(`Tropfen/qr1|${i}|${s}`),h,of(n,o));a={v:1,id:i,exp:s,s:$i(o),n:$i(h),c:$i(l)}}else a={v:1,id:i,exp:s,b:t};return{text:Tp+$i(Sr.default.deflate(af(a),{level:9})),id:i,exp:s,code:n||""}}function Qa(t){let e=String(t||"").trim();if(e.includes(sf))e=e.split(sf)[1];else if(/^tropfen-qr1:/i.test(e))e=e.slice(e.indexOf(":")+1);else throw new yt("Das ist kein Tropfen-QR.");e=e.split("&")[0];let n;try{let r=ji(e);if(r.length>65536)throw 0;let i=Sr.default.inflate(r);if(i.length>262144)throw 0;n=JSON.parse(Rt(i))}catch{throw new yt("Tropfen-QR besch\\xE4digt oder unvollst\\xE4ndig.")}if(!n||n.v!==1||typeof n.id!="string"||!Number.isInteger(n.exp))throw new yt("Tropfen-QR: unbekannte Version \\u2013 Tropfen aktualisieren.");return{id:n.id,exp:n.exp,needsCode:"c"in n,body:n}}function hf(t,e="",n=[],r=Date.now()/1e3){let i=Qa(t),s=i.body;if(n.includes(i.id))throw new yt("Dieser QR wurde auf diesem Ger\\xE4t schon benutzt (jeder Einmal-QR gilt nur einmal).","used");if(r>i.exp)throw new yt("Dieser QR ist abgelaufen \\u2013 bitte beim Absender einen neuen zeigen lassen.","expired");let a;if(i.needsCode){if(!e)throw new yt("Dieser QR ist mit einem Code gesch\\xFCtzt \\u2013 bitte den Code eingeben.","code");let o=null;try{o=kt(ji(s.c),N(`Tropfen/qr1|${s.id}|${s.exp}`),ji(s.n),of(e,ji(s.s)))}catch(h){if(h instanceof yt)throw h;o=null}if(!o)throw new yt("Code falsch (oder der QR wurde ver\\xE4ndert).","code");try{a=JSON.parse(Rt(Sr.default.inflate(o)))}catch{throw new yt("Tropfen-QR: Inhalt ung\\xFCltig.")}}else a=s.b;if(!a||typeof a!="object"||Array.isArray(a))throw new yt("Tropfen-QR: Inhalt ung\\xFCltig.");return{id:i.id,bund:a}}var st=null,qi=()=>{};function Np(t,e,n,r){let i=h=>$o(jo(h,e),n),s=Array.from(t);if(i(t)<=r)return[t];let a=[],o=s;for(;o.length;){if(i(o.join(""))<=r){a.push(o.join(""));break}let h=1,l=o.length-1;if(i(o[0])>r)throw new U("Zeichenlimit zu klein f\\xFCr Stufe "+n+".","input");for(;h<l;){let f=h+l+1>>1;i(o.slice(0,f).join(""))<=r?h=f:l=f-1}let c=h;for(let f=h;f>h*.6;f--)if(/\\s/.test(o[f-1])){c=f;break}a.push(o.slice(0,c).join("")),o=o.slice(c)}return a}var zp={async init(t){return await mo(t),!0},ping(){return"pong"},idxSeal(t,e){return nf(t,e)},idxOpen(t,e){return rf(t,e)},qrMake(t,e,n){return lf(JSON.parse(Tn(t)),e,n)},qrPeek(t){let e=Qa(t);return{id:e.id,exp:e.exp,needsCode:e.needsCode}},qrOpen(t,e,n,r){let i=hf(t,e,n||[]);return{id:i.id,k:Ue(JSON.stringify(i.bund),r||i.bund.name||"")}},async encode(t,e,n){return En(t,e,n)},async encodeParts(t,e,n,r){let i=Np(t,e,n,r),s=[];for(let a of i)s.push({plain:a,code:await En(a,e,n)});return s},async decode(t,e,n){return Fn(t,e,n)},async encryptFile(t,e,n,r,i){return Br(t,e,n,r,i||{})},async decryptFile(t,e){return Ur(t,e)},fingerprint(t){return Lr(t)},bundleToJson(t){return Tn(t)},bundleParse(t,e){return Ue(t,e)},live_start(t){return st=new Pi((e,n)=>qi(e,n)),st.start(t)},live_stop(){return st&&st.stop(),st=null,!0},live_audio(t){st&&st.audio(t)},live_connect(){return st.connect(),!0},live_disconnect(){return st.disconnect(),!0},live_test(){return st.test()},live_text(t){return st.sendText(t)},live_file(t,e){return st.sendFile(t,e)},async live_broadcast(t,e){return st.broadcast(t,e)},async live_broadcast_file(t,e,n){return st.broadcastFile(t,e,n)},live_options(t){return st.setOptions(t),!0},live_keyring(t,e){return st.setKeyring(t,e),!0},live_cancel(){return st.cancelBroadcast(),!0},forget(){return Mo(),!0},tarBuild(t,e){return Ho(t,e)},sync_run(t,e,n,r){e=e&&e.dev?e:Ya();let i=n.map(l=>Xc(l,r)),s=Wc(Va(t,e),...i),a=Xa(s,t,e),o=!i.length||i.length>1||i.some(l=>!Jc(l,s))?Ha(s,r):null,h=Object.values(s.items).filter(l=>!l.del).length;return{keyrings:a.keyrings,stats:{...a.stats,eintraege:h},dev:e,upload:o}},sync_export(t,e,n){e=e&&e.dev?e:Ya();let r=Va(t,e);return Xa(r,t,e),{blob:Ha(r,n),dev:e}}};function Lg(t){qi=t}async function cf(t,e){let n=zp[t];if(!n)throw new Error("unbekannt: "+t);return n(...e)}typeof WorkerGlobalScope<"u"&&typeof self<"u"&&self instanceof WorkerGlobalScope&&(qi=(t,e)=>self.postMessage({live:t},e||[]),self.onmessage=async t=>{let{id:e,op:n,args:r}=t.data;if(e==null){try{await cf(n,r)}catch(i){qi(["ev","log","\\u26A0 "+(i&&i.message||i)])}return}try{let i=await cf(n,r);self.postMessage({id:e,ok:!0,r:i},i&&i.data instanceof Uint8Array?[i.data.buffer]:i instanceof Uint8Array?[i.buffer]:[])}catch(i){self.postMessage({id:e,ok:!1,err:i&&i.message||String(i),kind:i&&i.kind||"error"})}});})();\n';

  // virt:tropfen:wasm
  var tropfen_wasm_default = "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rTcDoAEgA0EAKQOAiICAADcDQCADQcAAakEgaiEEA0AgAygCqAEhBQJAAkAgAkHAAEkNACAFDQAgAkFAaiECIANBwABqIAEQhICAgAAgAUHAAGohAQwBCyAEIAVqIAFBwAAgBWsiBSACIAUgAkkbIgX8CgAAIAIgBWshAiABIAVqIQEgAyAFIAMoAqgBaiIFNgKoASAFQcAARw0AIANBwABqIAQQhICAgAAgA0EANgKoAQsgAg0ACyADQcAAaiADEIWAgIAADAELIAMgASAC/AoAAAtBQCECA0AgA0HAAGogAmoiAUHAAGogAyACaiIFQcAAai0AAEE2czoAACABQcEAaiAFQcEAai0AAEE2czoAACABQcIAaiAFQcIAai0AAEE2czoAACABQcMAaiAFQcMAai0AAEE2czoAACACQQRqIgINAAsgAEEANgJoIABCwAA3A2AgAEEYakEAKQOYiICAADcCACAAQRBqQQApA5CIgIAANwIAIABBCGpBACkDiIiAgAA3AgAgAEEAKQOAiICAADcCACAAQSBqIQYgA0HAAGohAUHAACECA0AgACgCaCEFAkACQCACQcAASQ0AIAUNACAAIAEQhICAgAAgAkFAaiECIAFBwABqIQEMAQsgBiAFaiABQcAAIAVrIgUgAiAFIAJJGyIF/AoAACAAIAAoAmggBWoiBDYCaCACIAVrIQIgASAFaiEBIARBwABHDQAgACAGEISAgIAAIABBADYCaAsgAg0AC0FAIQIDQCADQcAAaiACaiIBQcAAaiADIAJqIgVBwABqLQAAQdwAczoAACABQcEAaiAFQcEAai0AAEHcAHM6AAAgAUHCAGogBUHCAGotAABB3ABzOgAAIAFBwwBqIAVBwwBqLQAAQdwAczoAACACQQRqIgINAAsgAEGIAWpBACkDmIiAgAA3AgAgAEGAAWpBACkDkIiAgAA3AgAgAEH4AGpBACkDiIiAgAA3AgAgAEEAKQOAiICAADcCcCAAQdgBakEANgIAIABB0AFqQsAANwMAIABBkAFqIQYgAEHwAGohByADQcAAaiEBQcAAIQIDQCAAKALYASEFAkACQCACQcAASQ0AIAUNACAHIAEQhICAgAAgAkFAaiECIAFBwABqIQEMAQsgBiAFaiABQcAAIAVrIgUgAiAFIAJJGyIF/AoAACAAIAAoAtgBIAVqIgQ2AtgBIAIgBWshAiABIAVqIQEgBEHAAEcNACAHIAYQhICAgAAgAEEANgLYAQsgAg0ACyADQQA6AAAgA0EAOgABIANBADoAAiADQQA6AAMgA0EAOgAEIANBADoABSADQQA6AAYgA0EAOgAHIANBADoACCADQQA6AAkgA0EAOgAKIANBADoACyADQQA6AAwgA0EAOgANIANBADoADiADQQA6AA8gA0EAOgAQIANBADoAESADQQA6ABIgA0EAOgATIANBADoAFCADQQA6ABUgA0EAOgAWIANBADoAFyADQQA6ABggA0EAOgAZIANBADoAGiADQQA6ABsgA0EAOgAcIANBADoAHSADQQA6AB4gA0EAOgAfIANBADoAICADQQA6ACEgA0EAOgAiIANBADoAIyADQQA6ACQgA0EAOgAlIANBADoAJiADQQA6ACcgA0EAOgAoIANBADoAKSADQQA6ACogA0EAOgArIANBADoALCADQQA6AC0gA0EAOgAuIANBADoALyADQQA6ADAgA0EAOgAxIANBADoAMiADQQA6ADMgA0EAOgA0IANBADoANSADQQA6ADYgA0EAOgA3IANBADoAOCADQQA6ADkgA0EAOgA6IANBADoAOyADQQA6ADwgA0EAOgA9IANBADoAPiADQQA6AD8gA0EAOgBAIANBADoAQSADQQA6AEIgA0EAOgBDIANBADoARCADQQA6AEUgA0EAOgBGIANBADoARyADQQA6AEggA0EAOgBJIANBADoASiADQQA6AEsgA0EAOgBMIANBADoATSADQQA6AE4gA0EAOgBPIANBADoAUCADQQA6AFEgA0EAOgBSIANBADoAUyADQQA6AFQgA0EAOgBVIANBADoAViADQQA6AFcgA0EAOgBYIANBADoAWSADQQA6AFogA0EAOgBbIANBADoAXCADQQA6AF0gA0EAOgBeIANBADoAXyADQQA6AGAgA0EAOgBhIANBADoAYiADQQA6AGMgA0EAOgBkIANBADoAZSADQQA6AGYgA0EAOgBnIANBADoAaCADQQA6AGkgA0EAOgBqIANBADoAayADQQA6AGwgA0EAOgBtIANBADoAbiADQQA6AG8gA0EAOgBwIANBADoAcSADQQA6AHIgA0EAOgBzIANBADoAdCADQQA6AHUgA0EAOgB2IANBADoAdyADQQA6AHggA0EAOgB5IANBADoAeiADQQA6AHsgA0EAOgB8IANBADoAfSADQQA6AH4gA0EAOgB/IANBsAFqJICAgIAAC9EDAQd/I4CAgIAAQSBrIgIkgICAgAAgACACEIWAgIAAIABB0AFqIgMgAykDAEIgfDcDACAAQZABaiEEIABB8ABqIQUgAiEGQSAhAwNAIAAoAtgBIQcCQAJAIANBwABJDQAgBw0AIAUgBhCEgICAACADQUBqIQMgBkHAAGohBgwBCyAEIAdqIAZBwAAgB2siByADIAcgA0kbIgf8CgAAIAAgACgC2AEgB2oiCDYC2AEgAyAHayEDIAYgB2ohBiAIQcAARw0AIAUgBBCEgICAACAAQQA2AtgBCyADDQALIAUgARCFgICAACACQQA6AAAgAkEAOgABIAJBADoAAiACQQA6AAMgAkEAOgAEIAJBADoABSACQQA6AAYgAkEAOgAHIAJBADoACCACQQA6AAkgAkEAOgAKIAJBADoACyACQQA6AAwgAkEAOgANIAJBADoADiACQQA6AA8gAkEAOgAQIAJBADoAESACQQA6ABIgAkEAOgATIAJBADoAFCACQQA6ABUgAkEAOgAWIAJBADoAFyACQQA6ABggAkEAOgAZIAJBADoAGiACQQA6ABsgAkEAOgAcIAJBADoAHSACQQA6AB4gAkEAOgAfIAJBIGokgICAgAAL5QIBA38jgICAgABB0AFrIgMkgICAgAAgA0EANgLIASADQThqQQApA9iSgIAANwMAIANBMGpBACkD0JKAgAA3AwAgA0EoakEAKQPIkoCAADcDACADQSBqQQApA8CSgIAANwMAIANBGGpBACkDuJKAgAA3AwAgA0EQakEAKQOwkoCAADcDACADQQhqQQApA6iSgIAANwMAIAMgAa03A8ABIANBACkDoJKAgAA3AwACQCABRQ0AIANBwABqIQQDQCADKALIASEFAkACQCABQYABSQ0AIAUNACABQYB/aiEBIAMgABCKgICAACAAQYABaiEADAELIAQgBWogAEGAASAFayIFIAEgBSABSRsiBfwKAAAgASAFayEBIAAgBWohACADIAUgAygCyAFqIgU2AsgBIAVBgAFHDQAgAyAEEIqAgIAAIANBADYCyAELIAENAAsLIAMgAhCLgICAACADQdABaiSAgICAAAu2BAICfxJ+I4CAgIAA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NwAoIAEgACkDMCIDQjiGIANCgP4Dg0IohoQgA0KAgPwHg0IYhiADQoCAgPgPg0IIhoSEIANCCIhCgICA+A+DIANCGIhCgID8B4OEIANCKIhCgP4DgyADQjiIhISENwAwIAEgACkDOCIDQjiGIANCgP4Dg0IohoQgA0KAgPwHg0IYhiADQoCAgPgPg0IIhoSEIANCCIhCgICA+A+DIANCGIhCgID8B4OEIANCKIhCgP4DgyADQjiIhISENwA4IAJBIGokgICAgAALBQBBoAMLkRkBBX8jgICAgABB0AJrIgMkgICAgAAgA0EAQYAB/AsAAkACQCACQYEBSQ0AIANBADYCyAIgA0G4AWpBACkD2JKAgAA3AwAgA0GwAWpBACkD0JKAgAA3AwAgA0GoAWpBACkDyJKAgAA3AwAgA0GgAWpBACkDwJKAgAA3AwAgA0GYAWpBACkDuJKAgAA3AwAgA0GQAWpBACkDsJKAgAA3AwAgA0GIAWpBACkDqJKAgAA3AwAgAyACrTcDwAIgA0EAKQOgkoCAADcDgAEgA0HAAWohBANAIAMoAsgCIQUCQAJAIAJBgAFJDQAgBQ0AIAJBgH9qIQIgA0GAAWogARCKgICAACABQYABaiEBDAELIAQgBWogAUGAASAFayIFIAIgBSACSRsiBfwKAAAgAiAFayECIAEgBWohASADIAUgAygCyAJqIgU2AsgCIAVBgAFHDQAgA0GAAWogBBCKgICAACADQQA2AsgCCyACDQALIANBgAFqIAMQi4CAgAAMAQsgAyABIAL8CgAAC0GAfyECA0AgA0GAAWogAmoiAUGAAWogAyACaiIFQYABai0AAEE2czoAACABQYEBaiAFQYEBai0AAEE2czoAACABQYIBaiAFQYIBai0AAEE2czoAACABQYMBaiAFQYMBai0AAEE2czoAACACQQRqIgINAAsgAEEANgLIASAAQoABNwPAASAAQThqQQApA9iSgIAANwMAIABBMGpBACkD0JKAgAA3AwAgAEEoakEAKQPIkoCAADcDACAAQSBqQQApA8CSgIAANwMAIABBGGpBACkDuJKAgAA3AwAgAEEQakEAKQOwkoCAADcDACAAQQhqQQApA6iSgIAANwMAIABBACkDoJKAgAA3AwAgAEHAAGohBiADQYABaiEBQYABIQIDQCAAKALIASEFAkACQCACQYABSQ0AIAUNACAAIAEQioCAgAAgAkGAf2ohAiABQYABaiEBDAELIAYgBWogAUGAASAFayIFIAIgBSACSRsiBfwKAAAgACAAKALIASAFaiIENgLIASACIAVrIQIgASAFaiEBIARBgAFHDQAgACAGEIqAgIAAIABBADYCyAELIAINAAtBgH8hAgNAIANBgAFqIAJqIgFBgAFqIAMgAmoiBUGAAWotAABB3ABzOgAAIAFBgQFqIAVBgQFqLQAAQdwAczoAACABQYIBaiAFQYIBai0AAEHcAHM6AAAgAUGDAWogBUGDAWotAABB3ABzOgAAIAJBBGoiAg0ACyAAQYgCakEAKQPYkoCAADcDACAAQYACakEAKQPQkoCAADcDACAAQfgBakEAKQPIkoCAADcDACAAQfABakEAKQPAkoCAADcDACAAQegBakEAKQO4koCAADcDACAAQeABakEAKQOwkoCAADcDACAAQdgBakEAKQOokoCAADcDACAAQQApA6CSgIAANwPQASAAQZgDakEANgIAIABBkANqQoABNwMAIABBkAJqIQYgAEHQAWohByADQYABaiEBQYABIQIDQCAAKAKYAyEFAkACQCACQYABSQ0AIAUNACAHIAEQioCAgAAgAkGAf2ohAiABQYABaiEBDAELIAYgBWogAUGAASAFayIFIAIgBSACSRsiBfwKAAAgACAAKAKYAyAFaiIENgKYAyACIAVrIQIgASAFaiEBIARBgAFHDQAgByAGEIqAgIAAIABBADYCmAMLIAINAAsgA0EAOgAAIANBADoAASADQQA6AAIgA0EAOgADIANBADoABCADQQA6AAUgA0EAOgAGIANBADoAByADQQA6AAggA0EAOgAJIANBADoACiADQQA6AAsgA0EAOgAMIANBADoADSADQQA6AA4gA0EAOgAPIANBADoAECADQQA6ABEgA0EAOgASIANBADoAEyADQQA6ABQgA0EAOgAVIANBADoAFiADQQA6ABcgA0EAOgAYIANBADoAGSADQQA6ABogA0EAOgAbIANBADoAHCADQQA6AB0gA0EAOgAeIANBADoAHyADQQA6ACAgA0EAOgAhIANBADoAIiADQQA6ACMgA0EAOgAkIANBADoAJSADQQA6ACYgA0EAOgAnIANBADoAKCADQQA6ACkgA0EAOgAqIANBADoAKyADQQA6ACwgA0EAOgAtIANBADoALiADQQA6AC8gA0EAOgAwIANBADoAMSADQQA6ADIgA0EAOgAzIANBADoANCADQQA6ADUgA0EAOgA2IANBADoANyADQQA6ADggA0EAOgA5IANBADoAOiADQQA6ADsgA0EAOgA8IANBADoAPSADQQA6AD4gA0EAOgA/IANBADoAQCADQQA6AEEgA0EAOgBCIANBADoAQyADQQA6AEQgA0EAOgBFIANBADoARiADQQA6AEcgA0EAOgBIIANBADoASSADQQA6AEogA0EAOgBLIANBADoATCADQQA6AE0gA0EAOgBOIANBADoATyADQQA6AFAgA0EAOgBRIANBADoAUiADQQA6AFMgA0EAOgBUIANBADoAVSADQQA6AFYgA0EAOgBXIANBADoAWCADQQA6AFkgA0EAOgBaIANBADoAWyADQQA6AFwgA0EAOgBdIANBADoAXiADQQA6AF8gA0EAOgBgIANBADoAYSADQQA6AGIgA0EAOgBjIANBADoAZCADQQA6AGUgA0EAOgBmIANBADoAZyADQQA6AGggA0EAOgBpIANBADoAaiADQQA6AGsgA0EAOgBsIANBADoAbSADQQA6AG4gA0EAOgBvIANBADoAcCADQQA6AHEgA0EAOgByIANBADoAcyADQQA6AHQgA0EAOgB1IANBADoAdiADQQA6AHcgA0EAOgB4IANBADoAeSADQQA6AHogA0EAOgB7IANBADoAfCADQQA6AH0gA0EAOgB+IANBADoAfyADQQA6AIABIANBADoAgQEgA0EAOgCCASADQQA6AIMBIANBADoAhAEgA0EAOgCFASADQQA6AIYBIANBADoAhwEgA0EAOgCIASADQQA6AIkBIANBADoAigEgA0EAOgCLASADQQA6AIwBIANBADoAjQEgA0EAOgCOASADQQA6AI8BIANBADoAkAEgA0EAOgCRASADQQA6AJIBIANBADoAkwEgA0EAOgCUASADQQA6AJUBIANBADoAlgEgA0EAOgCXASADQQA6AJgBIANBADoAmQEgA0EAOgCaASADQQA6AJsBIANBADoAnAEgA0EAOgCdASADQQA6AJ4BIANBADoAnwEgA0EAOgCgASADQQA6AKEBIANBADoAogEgA0EAOgCjASADQQA6AKQBIANBADoApQEgA0EAOgCmASADQQA6AKcBIANBADoAqAEgA0EAOgCpASADQQA6AKoBIANBADoAqwEgA0EAOgCsASADQQA6AK0BIANBADoArgEgA0EAOgCvASADQQA6ALABIANBADoAsQEgA0EAOgCyASADQQA6ALMBIANBADoAtAEgA0EAOgC1ASADQQA6ALYBIANBADoAtwEgA0EAOgC4ASADQQA6ALkBIANBADoAugEgA0EAOgC7ASADQQA6ALwBIANBADoAvQEgA0EAOgC+ASADQQA6AL8BIANBADoAwAEgA0EAOgDBASADQQA6AMIBIANBADoAwwEgA0EAOgDEASADQQA6AMUBIANBADoAxgEgA0EAOgDHASADQQA6AMgBIANBADoAyQEgA0EAOgDKASADQQA6AMsBIANBADoAzAEgA0EAOgDNASADQQA6AM4BIANBADoAzwEgA0EAOgDQASADQQA6ANEBIANBADoA0gEgA0EAOgDTASADQQA6ANQBIANBADoA1QEgA0EAOgDWASADQQA6ANcBIANBADoA2AEgA0EAOgDZASADQQA6ANoBIANBADoA2wEgA0EAOgDcASADQQA6AN0BIANBADoA3gEgA0EAOgDfASADQQA6AOABIANBADoA4QEgA0EAOgDiASADQQA6AOMBIANBADoA5AEgA0EAOgDlASADQQA6AOYBIANBADoA5wEgA0EAOgDoASADQQA6AOkBIANBADoA6gEgA0EAOgDrASADQQA6AOwBIANBADoA7QEgA0EAOgDuASADQQA6AO8BIANBADoA8AEgA0EAOgDxASADQQA6APIBIANBADoA8wEgA0EAOgD0ASADQQA6APUBIANBADoA9gEgA0EAOgD3ASADQQA6APgBIANBADoA+QEgA0EAOgD6ASADQQA6APsBIANBADoA/AEgA0EAOgD9ASADQQA6AP4BIANBADoA/wEgA0HQAmokgICAgAALtwEBA38gACAAKQPAASACrXw3A8ABAkAgAkUNACAAQcAAaiEDA0AgACgCyAEhBAJAAkAgAkGAAUkNACAEDQAgACABEIqAgIAAIAJBgH9qIQIgAUGAAWohAQwBCyADIARqIAFBgAEgBGsiBCACIAQgAkkbIgT8CgAAIAAgACgCyAEgBGoiBTYCyAEgAiAEayECIAEgBGohASAFQYABRw0AIAAgAxCKgICAACAAQQA2AsgBCyACDQALCwvOBgEHfyOAgICAAEHAAGsiAiSAgICAACAAIAIQi4CAgAAgAEGQA2oiAyADKQMAQsAAfDcDACAAQZACaiEEIABB0AFqIQUgAiEGQcAAIQMDQCAAKAKYAyEHAkACQCADQYABSQ0AIAcNACAFIAYQioCAgAAgA0GAf2ohAyAGQYABaiEGDAELIAQgB2ogBkGAASAHayIHIAMgByADSRsiB/wKAAAgACAAKAKYAyAHaiIINgKYAyADIAdrIQMgBiAHaiEGIAhBgAFHDQAgBSAEEIqAgIAAIABBADYCmAMLIAMNAAsgBSABEIuAgIAAIAJBADoAACACQQA6AAEgAkEAOgACIAJBADoAAyACQQA6AAQgAkEAOgAFIAJBADoABiACQQA6AAcgAkEAOgAIIAJBADoACSACQQA6AAogAkEAOgALIAJBADoADCACQQA6AA0gAkEAOgAOIAJBADoADyACQQA6ABAgAkEAOgARIAJBADoAEiACQQA6ABMgAkEAOgAUIAJBADoAFSACQQA6ABYgAkEAOgAXIAJBADoAGCACQQA6ABkgAkEAOgAaIAJBADoAGyACQQA6ABwgAkEAOgAdIAJBADoAHiACQQA6AB8gAkEAOgAgIAJBADoAISACQQA6ACIgAkEAOgAjIAJBADoAJCACQQA6ACUgAkEAOgAmIAJBADoAJyACQQA6ACggAkEAOgApIAJBADoAKiACQQA6ACsgAkEAOgAsIAJBADoALSACQQA6AC4gAkEAOgAvIAJBADoAMCACQQA6ADEgAkEAOgAyIAJBADoAMyACQQA6ADQgAkEAOgA1IAJBADoANiACQQA6ADcgAkEAOgA4IAJBADoAOSACQQA6ADogAkEAOgA7IAJBADoAPCACQQA6AD0gAkEAOgA+IAJBADoAP0EAIQYDQCAAIAZqIgNBADoAACADQQFqQQA6AAAgA0ECakEAOgAAIANBA2pBADoAACADQQRqQQA6AAAgA0EFakEAOgAAIANBBmpBADoAACADQQdqQQA6AAAgA0EIakEAOgAAIANBCWpBADoAACADQQpqQQA6AAAgA0ELakEAOgAAIANBDGpBADoAACAGQQ1qIgZBoANHDQALIAJBwABqJICAgIAAC+sBAQF/I4CAgIAAQaADayIFJICAgIAAIAUgACABEI2AgIAAIAUgBSkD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DQALQcAAIQsgCEEQaiAIQdAGahCPgICAACAGIAhB0AZqIAdBwAAgB0HAAEkbIgH8CgAAIAggDEEBaiIMOgAPIAYgAWohBkEAIQAgByABayIHDQALCyAIQQA6AJAHIAhBADoAkQcgCEEAOgCSByAIQQA6AJMHIAhBADoAlAcgCEEAOgCVByAIQQA6AJYHIAhBADoAlwcgCEEAOgCYByAIQQA6AJkHIAhBADoAmgcgCEEAOgCbByAIQQA6AJwHIAhBADoAnQcgCEEAOgCeByAIQQA6AJ8HIAhBADoAoAcgCEEAOgChByAIQQA6AKIHIAhBADoAowcgCEEAOgCkByAIQQA6AKUHIAhBADoApgcgCEEAOgCnByAIQQA6AKgHIAhBADoAqQcgCEEAOgCqByAIQQA6AKsHIAhBADoArAcgCEEAOgCtByAIQQA6AK4HIAhBADoArwcgCEEAOgCwByAIQQA6ALEHIAhBADoAsgcgCEEAOgCzByAIQQA6ALQHIAhBADoAtQcgCEEAOgC2ByAIQQA6ALcHIAhBADoAuAcgCEEAOgC5ByAIQQA6ALoHIAhBADoAuwcgCEEAOgC8ByAIQQA6AL0HIAhBADoAvgcgCEEAOgC/ByAIQQA6AMAHIAhBADoAwQcgCEEAOgDCByAIQQA6AMMHIAhBADoAxAcgCEEAOgDFByAIQQA6AMYHIAhBADoAxwcgCEEAOgDIByAIQQA6AMkHIAhBADoAygcgCEEAOgDLByAIQQA6AMwHIAhBADoAzQcgCEEAOgDOByAIQQA6AM8HIAhBADoA0AYgCEEAOgDRBiAIQQA6ANIGIAhBADoA0wYgCEEAOgDUBiAIQQA6ANUGIAhBADoA1gYgCEEAOgDXBiAIQQA6ANgGIAhBADoA2QYgCEEAOgDaBiAIQQA6ANsGIAhBADoA3AYgCEEAOgDdBiAIQQA6AN4GIAhBADoA3wYgCEEAOgDgBiAIQQA6AOEGIAhBADoA4gYgCEEAOgDjBiAIQQA6AOQGIAhBADoA5QYgCEEAOgDmBiAIQQA6AOcGIAhBADoA6AYgCEEAOgDpBiAIQQA6AOoGIAhBADoA6wYgCEEAOgDsBiAIQQA6AO0GIAhBADoA7gYgCEEAOgDvBiAIQQA6APAGIAhBADoA8QYgCEEAOgDyBiAIQQA6APMGIAhBADoA9AYgCEEAOgD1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IANBADoAAyADQQA6AAQgA0EAOgAFIANBADoABiADQQA6AAcgAykDCCEJIANBADoACCADQQA6AAkgA0EAOgAKIANBADoACyADQQA6AAwgA0EAOgANIANBADoADiADQQA6AA8gA0EAOgAQIANBADoAESADQQA6ABIgA0EAOgATIANBADoAFCADQQA6ABUgA0EAOgAWIANBADoAFyAEQQA6AAAgA0EAOgAZIANBADoAGiADQQA6ABsgA0EAOgAcIANBADoAHSADQQA6AB4gA0EAOgAfIAVBADoAACADQQA6ACEgA0EAOgAiIANBADoAIyADQQA6ACQgA0EAOgAlIANBADoAJiADQQA6ACcgBkEAOgAAIANBADoAKSADQQA6ACogA0EAOgArIANBADoALCADQQA6AC0gA0EAOgAuIANBADoALyADKAIwIQAgA0EAOgAwIANBADoAMSADQQA6ADIgA0EAOgAzIAMpAjQhCiADQQA6ADQgA0EAOgA1IANBADoANiADQQA6ADcgB0EAOgAAIAIgCDcAACACIAA2ABAgAiAKNwAUIAIgCTcACCACIAMoAjw2ABwgA0EAOgA5IANBADoAOiADQQA6ADsgA0EAOgA8IANBADoAPSADQQA6AD4gA0EAOgA/IANBwABqJICAgIAAC9cfAQZ/I4CAgIAAQdABayIGJICAgIAAIAZB5QA6AMABIAZB+AA6AL8BIAZB8AA6AL4BIAZB4QA6AL0BIAZB7gA6ALwBIAZB5AA6ALsBIAZBIDoAugEgBkEzOgC5ASAGQTI6ALgBIAZBLToAtwEgBkHiADoAtgEgBkH5ADoAtQEgBkH0ADoAtAEgBkHlADoAswEgBkEgOgCyASAGQesAOgCxASAALQADIQcgAC0AAiEIIAAtAAEhCSAGIAAtAAA6ALABIAYgCToArwEgBiAIOgCuASAGIAc6AK0BIAAtAAchByAALQAGIQggAC0ABSEJIAYgAC0ABDoArAEgBiAJOgCrASAGIAg6AKoBIAYgBzoAqQEgAC0ACyEHIAAtAAohCCAALQAJIQkgBiAALQAIOgCoASAGIAk6AKcBIAYgCDoApgEgBiAHOgClASAALQAPIQcgAC0ADiEIIAAtAA0hCSAGIAAtAAw6AKQBIAYgCToAowEgBiAIOgCiASAGIAc6AKEBIAAtABMhByAALQASIQgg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aiERQQQhCkEEIRIDQAJAIApBgAFHDQAgCSAJKQPAIEKAAXw3A8AgQQAhCiAJQYAgaiAPQQAQoICAgAAgCUEANgLIIQsgDyAKaiARQYABIAprIgogEiAKIBJJGyIT/AoAACAJIAkoAsghIBNqIgo2AsghIBEgE2ohESASIBNrIhINAAsgCSAFNgDQISAJQdAhaiERQQQhEgNAAkAgCkGAAUcNACAJIAkpA8AgQoABfDcDwCBBACEKIAlBgCBqIA9BABCggICAACAJQQA2AsghCyAPIApqIBFBgAEgCmsiCiASIAogEkkbIhP8CgAAIAkgCSgCyCEgE2oiCjYCyCEgESATaiERIBIgE2siEg0ACyAJIAQ2ANAhIAlB0CFqIRFBBCESA0ACQCAKQYABRw0AIAkgCSkDwCBCgAF8NwPAIEEAIQogCUGAIGogD0EAEKCAgIAAIAlBADYCyCELIA8gCmogEUGAASAKayIKIBIgCiASSRsiE/wKAAAgCSAJKALIISATaiIKNgLIISARIBNqIREgEiATayISDQALIAlBEzYA0CEgCUHQIWohEUEEIRIDQAJAIApBgAFHDQAgCSAJKQPAIEKAAXw3A8AgQQAhCiAJQYAgaiAPQQAQoICAgAAgCUEANgLIIQsgDyAKaiARQYABIAprIgogEiAKIBJJGyIT/AoAACAJIAkoAsghIBNqIgo2AsghIBEgE2ohESASIBNrIhINAAsgCUECNgDQISAJQdAhaiERQQQhEgNAAkAgCkGAAUcNACAJIAkpA8AgQoABfDcDwCBBACEKIAlBgCBqIA9BABCggICAACAJQQA2AsghCyAPIApqIBFBgAEgCmsiCiASIAogEkkbIhP8CgAAIAkgCSgCyCEgE2oiCjYCyCEgESATaiERIBIgE2siEg0ACyAJIAE2ANAhIAlB0CFqIRFBBCESA0ACQCAKQYABRw0AIAkgCSkDwCBCgAF8NwPAIEEAIQogCUGAIGogD0EAEKCAgIAAIAlBADYCyCELIA8gCmogEUGAASAKayIKIBIgCiASSRsiE/wKAAAgCSAJKALIISATaiIKNgLIISARIBNqIREgEiATayISDQALAkAgAUUNAANAAkAgCkGAAUcNACAJIAkpA8AgQoABfDcDwCBBACEKIAlBgCBqIA9BABCggICAACAJQQA2AsghCyAPIApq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DQALIAkgHzoAlyogCSAgOgCWKiAJICE6AJUqIAkgHjoAlCogCUEBNgKQKiAiIBc3AwAgIyAYNwMAICQgGTcDACAlIBo3AwAgAiAbNwMAIAAgHDcDACAFIB03AwAgCULIkveV/8z5hOoANwOAGCAJQcAANgLMGSAJQgA3A8AYIAlBBDYCyBkgCUGACDYCyBggFSAJQdApakHIAPwKAAAgCUHMADYCyBkgCUGAGGogCUGAEGoQoYCAgAAgJiASKQMANwMAICcgEykDADcDACAJIAkpA4gQNwPYISAJIAkpA4AQNwPQIUHgByERIBYhDwNAIAUgHTcDACAAIBw3AwAgAiAbNwMAICUgGjcDACAkIBk3AwAgIyAYNwMAICIgFzcDACAJQcAANgLMGSAJQgA3A8AYIAlCyJL3lf/M+YTqADcDgBggKSAqKQMANwMAICsgLCkDADcDACAtIC4pAwA3AwAgLyAwKQMANwMAIDEgEikDADcDACAyIBMpAwA3AwAgMyAJKQOIEDcDACAKIAkpA4AQNwMAIAlBwAA2AsgZIAlBgBhqIAlBgBBqEKGAgIAAIA9BGGogEikDADcAACAPQRBqIBMpAwA3AAAgD0EIaiAJKQOIEDcAACAPIAkpA4AQNwAAIA9BIGohDyARQWBqIhFBwABLDQALQQAhESAFQQApA9iSgIAANwMAIABBACkD0JKAgAA3AwAgAkEAKQPIkoCAADcDACAlQQApA8CSgIAANwMAICRBACkDuJKAgAA3AwAgI0EAKQOwkoCAADcDACAiQQApA6iSgIAANwMAIAlBwAA2AswZIAlCADcDwBggCULIkveV/8z5hOoANwOAGCApICopAwA3AwAgKyAsKQMANwMAIC0gLikDADcDACAvIDApAwA3AwAgMSASKQMANwMAIDIgEykDADcDACAzIAkpA4gQNwMAIAogCSkDgBA3AwAgCUHAADYCyBkgCUGAGGogDxChgICAACAoQYAIaiEDQQAhEwNAIAMgE0EDdGoiDyAJQdAhaiARaiISKQMANwMAIA9BCGogEkEIaikDADcDACAPQRBqIBJBEGopAwA3AwAgD0EYaiASQRhqKQMANwMAIBNBBGohEyARQSBqIhFBgAhHDQALIB5BAWoiHiAURw0ACyAMIBBrISIgDCAQQX9zaiEjIBStITQgDK0hGyAErSE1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IR0DQCAJQeAqakE4aiAXNwMAIAlB4CpqQTBqIBg3AwAgCUHgKmpBKGogGTcDACAJQeAqakEgaiAaNwMAIAlB4CpqQRhqIBs3AwAgCUHgKmpBEGogHDcDACAJQeAqakEIaiAdNwMAIAlBwAA2AqwsIAlCADcDoCsgCULIkveV/8z5hOoANwPgKiAKQThqIAlBoCpqQThqKQMANwMAIApBMGogCUGgKmpBMGopAwA3AwAgCkEoaiAJQaAqakEoaikDADcDACAKQSBqIAlBoCpqQSBqKQMANwMAIApBGGogEykDADcDACAKQRBqIAwpAwA3AwAgCkEIaiAJKQOoKjcDACAKIAkpA6AqNwMAIAlBwAA2AqgsIAlB4CpqIAlBoCpqEKGAgIAAIA9BGGogEykDADcAACAPQRBqIAwpAwA3AAAgD0EIaiAJKQOoKjcAACAPIAkpA6AqNwAAIA9BIGohDyASQWBqIhJBwABLDQALCyAJQeAqakE4akEAKQPYkoCAADcDACAJQeAqakEwakEAKQPQkoCAADcDACAJQeAqakEoakEAKQPIkoCAADcDACAJQeAqakEgakEAKQPAkoCAADcDACAJQeAqakEYakEAKQO4koCAADcDACAJQeAqakEQakEAKQOwkoCAADcDACAJQeAqakEIakEAKQOokoCAADcDACAJQgA3A6ArIAkgEjYCrCwgCSASrUKIkveV/8z5hOoAhTcD4CogCkE4aiAJQaAqakE4aikDADcDACAKQTBqIAlBoCpqQTBqKQMANwMAIApBKGogCUGgKmpBKGopAwA3AwAgCkEgaiAJQaAqakEgaikDADcDACAKQRhqIBMpAwA3AwAgCkEQaiAMKQMANwMAIApBCGogCSkDqCo3AwAgCiAJKQOgKjcDACAJQcAANgKoLCAJQeAqaiAPEKGAgIAACwJAIA5FDQAgDSEKA0AgCkEAOgAAIApBADoAASAKQQA6AAIgCkEAOgADIApBADoABCAKQQA6AAUgCkEAOgAGIApBADoAByAKQQhqIQogDkF4aiIODQALC0EAIQ8DQCAJQdAhaiAPaiIKQQA6AAAgCkEBakEAOgAAIApBAmpBADoAACAKQQNqQQA6AAAgCkEEakEAOgAAIApBBWpBADoAACAKQQZqQQA6AAAgCkEHakEAOgAAIA9BCGoiD0GACEcNAAtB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EoU3AyggACAHIAApAzCFIASFNwMwIAAgBiAAKQM4hSAPhTcDOAu2AQEDfyOAgICAAEHAAGsiAiSAgICAACAAIAApA0AgACgCyAEiA618NwNAIAMgAEHIAGoiBGpBAEGAASADa/wLACAAIARBARCggICAACACIAApAwA3AwAgAiAAKQMINwMIIAIgACkDEDcDECACIAApAxg3AxggAiAAKQMgNwMgIAIgACkDKDcDKCACIAApAzA3AzAgAiAAKQM4NwM4IAEgAiAAKALMAfwKAAAgAkHAAGokgICAgAAL1RkUBX8FfgF/AX4BfwF+AX8BfgF/An4BfwF+AX8DfgF/AX4BfwF+AX8DfiOAgICAAEGAEGsiBCSAgICAAEEAIQUDQCAEQYAIaiAFaiIGIAAgBWoiBykDACABIAVqIggpAwCFNwMAIAZBCGogB0EIaikDACAIQQhqKQMAhTcDACAFQRBqIgVBgAhHDQALIAQgBEGACGpBgAj8CgAAAkAgA0UNAEGAeCEFA0AgBCAFaiIGQYAIaiIHIAcpAwAgAiAFaiIHQYAIaikDAIU3AwAgBkGICGoiCCAIKQMAIAdBiAhqKQMAhTcDACAGQZAIaiIIIAgpAwAgB0GQCGopAwCFNwMAIAZBmAhqIgYgBikDACAHQZgIaikDAIU3AwAgBUEgaiIFDQALC0EAIQYDQCAEQYAIaiAGaiIFIAVBOGoiBykDACIJIAVBGGoiCCkDACIKfCAKQgGGQv7///8fgyAJQv////8Pg358IgogBUH4AGoiASkDAIVCIIkiCyAFQdgAaiIAKQMAIgx8IAxCAYZC/v///x+DIAtC/////w+DfnwiDCAJhUIoiSIJIAp8IAlC/////w+DIApCAYZC/v///x+DfnwiCiALhUIwiSILIAVBKGoiAykDACINIAVBCGoiDikDACIPfCAPQgGGQv7///8fgyANQv////8Pg358Ig8gBUHoAGoiECkDAIVCIIkiESAFQcgAaiISKQMAIhN8IBNCAYZC/v///x+DIBFC/////w+DfnwiEyANhUIoiSINIA98IA1C/////w+DIA9CAYZC/v///x+DfnwiDyARhUIwiSIRIBN8IBFC/////w+DIBNCAYZC/v///x+DfnwiEyANhUIBiSINIAVBIGoiFCkDACIVIAUpAwAiFnwgFkIBhkL+////H4MgFUL/////D4N+fCIWIAVB4ABqIhcpAwCFQiCJIhggBUHAAGoiGSkDACIafCAaQgGGQv7///8fgyAYQv////8Pg358IhogFYVCKIkiFSAWfCAVQv////8PgyAWQgGGQv7///8fg358IhZ8IA1C/////w+DIBZCAYZC/v///x+DfnwiG4VCIIkiHCAFQTBqIh0pAwAiHiAFQRBqIh8pAwAiIHwgIEIBhkL+////H4MgHkL/////D4N+fCIgIAVB8ABqIiEpAwCFQiCJIiIgBUHQAGoiBSkDACIjfCAjQgGGQv7///8fgyAiQv////8Pg358IiMgHoVCKIkiHiAgfCAeQv////8PgyAgQgGGQv7///8fg358IiAgIoVCMIkiIiAjfCAiQv////8PgyAjQgGGQv7///8fg358IiN8IBxC/////w+DICNCAYZC/v///x+DfnwiJCANhUIoiSINIBt8IA1C/////w+DIBtCAYZC/v///x+DfnwiGzcDACABIBsgHIVCMIkiGzcDACAFIBsgJHwgG0L/////D4MgJEIBhkL+////H4N+fCIbNwMAIAMgGyANhUIBiTcDACAXIAsgDHwgC0L/////D4MgDEIBhkL+////H4N+fCILICMgHoVCAYkiDCAPfCAMQv////8PgyAPQgGGQv7///8fg358Ig0gFiAYhUIwiSIPhUIgiSIWfCALQgGGQv7///8fgyAWQv////8Pg358IhggDIVCKIkiDCANfCAMQv////8PgyANQgGGQv7///8fg358IhsgFoVCMIkiDTcDACAOIBs3AwAgACANIBh8IA1C/////w+DIBhCAYZC/v///x+DfnwiDTcDACAdIA0gDIVCAYk3AwAgECALIAmFQgGJIgkgIHwgCUL/////D4MgIEIBhkL+////H4N+fCILIBGFQiCJIgwgDyAafCAPQv////8PgyAaQgGGQv7///8fg358Ig18IAxC/////w+DIA1CAYZC/v///x+DfnwiDyAJhUIoiSIJIAt8IAlC/////w+DIAtCAYZC/v///x+DfnwiESAMhUIwiSILNwMAIB8gETcDACAZIAsgD3wgC0L/////D4MgD0IBhkL+////H4N+fCILNwMAIAcgCyAJhUIBiTcDACAhIAogDSAVhUIBiSIJfCAKQgGGQv7///8fgyAJQv////8Pg358IgogIoVCIIkiCyATfCALQv////8PgyATQgGGQv7///8fg358IgwgCYVCKIkiCSAKfCAJQv////8PgyAKQgGGQv7///8fg358Ig0gC4VCMIkiCjcDACAIIA03AwAgEiAKIAx8IApC/////w+DIAxCAYZC/v///x+DfnwiCjcDACAUIAogCYVCAYk3AwAgBkGAAWoiBkGACEcNAAtBACEGA0AgBEGACGogBmoiBSAFQYgDaiIHKQMAIgkgBUGIAWoiCCkDACIKfCAKQgGGQv7///8fgyAJQv////8Pg358IgogBUGIB2oiASkDAIVCIIkiCyAFQYgFaiIAKQMAIgx8IAxCAYZC/v///x+DIAtC/////w+DfnwiDCAJhUIoiSIJIAp8IAlC/////w+DIApCAYZC/v///x+DfnwiCiALhUIwiSILIAVBiAJqIgMpAwAiDSAFQQhqIg4pAwAiD3wgD0IBhkL+////H4MgDUL/////D4N+fCIPIAVBiAZqIhApAwCFQiCJIhEgBUGIBGoiEikDACITfCATQgGGQv7///8fgyARQv////8Pg358IhMgDYVCKIkiDSAPfCANQv////8PgyAPQgGGQv7///8fg358Ig8gEYVCMIkiESATfCARQv////8PgyATQgGGQv7///8fg358IhMgDYVCAYkiDSAFQYACaiIUKQMAIhUgBSkDACIWfCAWQgGGQv7///8fgyAVQv////8Pg358IhYgBUGABmoiFykDAIVCIIkiGCAFQYAEaiIZKQMAIhp8IBpCAYZC/v///x+DIBhC/////w+DfnwiGiAVhUIoiSIVIBZ8IBVC/////w+DIBZCAYZC/v///x+DfnwiFnwgDUL/////D4MgFkIBhkL+////H4N+fCIbhUIgiSIcIAVBgANqIh0pAwAiHiAFQYABaiIfKQMAIiB8ICBCAYZC/v///x+DIB5C/////w+DfnwiICAFQYAHaiIhKQMAhUIgiSIiIAVBgAVqIgUpAwAiI3wgI0IBhkL+////H4MgIkL/////D4N+fCIjIB6FQiiJIh4gIHwgHkL/////D4MgIEIBhkL+////H4N+fCIgICKFQjCJIiIgI3wgIkL/////D4MgI0IBhkL+////H4N+fCIjfCAcQv////8PgyAjQgGGQv7///8fg358IiQgDYVCKIkiDSAbfCANQv////8PgyAbQgGGQv7///8fg358Ihs3AwAgASAbIByFQjCJIhs3AwAgBSAbICR8IBtC/////w+DICRCAYZC/v///x+DfnwiGzcDACADIBsgDYVCAYk3AwAgFyALIAx8IAtC/////w+DIAxCAYZC/v///x+DfnwiCyAjIB6FQgGJIgwgD3wgDEL/////D4MgD0IBhkL+////H4N+fCINIBYgGIVCMIkiD4VCIIkiFnwgC0IBhkL+////H4MgFkL/////D4N+fCIYIAyFQiiJIgwgDXwgDEL/////D4MgDUIBhkL+////H4N+fCIbIBaFQjCJIg03AwAgDiAbNwMAIAAgDSAYfCANQv////8PgyAYQgGGQv7///8fg358Ig03AwAgHSANIAyFQgGJNwMAIBAgCyAJhUIBiSIJICB8IAlC/////w+DICBCAYZC/v///x+DfnwiCyARhUIgiSIMIA8gGnwgD0L/////D4MgGkIBhkL+////H4N+fCINfCAMQv////8PgyANQgGGQv7///8fg358Ig8gCYVCKIkiCSALfCAJQv////8PgyALQgGGQv7///8fg358IhEgDIVCMIkiCzcDACAfIBE3AwAgGSALIA98IAtC/////w+DIA9CAYZC/v///x+DfnwiCzcDACAHIAsgCYVCAYk3AwAgISAKIA0gFYVCAYkiCXwgCkIBhkL+////H4MgCUL/////D4N+fCIKICKFQiCJIgsgE3wgC0L/////D4MgE0IBhkL+////H4N+fCIMIAmFQiiJIgkgCnwgCUL/////D4MgCkIBhkL+////H4N+fCINIAuFQjCJIgo3AwAgCCANNwMAIBIgCiAMfCAKQv////8PgyAMQgGGQv7///8fg358Igo3AwAgFCAKIAmFQgGJNwMAIAZBEGoiBkGAAUcNAAtBgHghBQNAIAIgBWoiBkGACGogBEGACGogBWoiB0GACGopAwAgBCAFaiIIQYAIaikDAIU3AwAgBkGICGogB0GICGopAwAgCEGICGopAwCFNwMAIAVBEGoiBQ0ACyAEQYAQaiSAgICAAAuPDQEcf0F+IQkCQCAEQQJJDQAgBCAEQX9qIgpxDQAgBUUNACAGRQ0AAkBBACgCoJSAgAAiCw0AQQBBsJSQgABBD2pBcHEiCzYCoJSAgAALAkACQAJAIAsgBUEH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BgEFDwsJDgMMDQAAAQIDBAUGBwgJCgsMDQ4PDgoECAkPDQYBDAACCwcFAwDlAwRuYW1lAAsKdGNvcmUud2FzbQGwAyYABXRtYXJrAQZ0cmVzZXQCBnRhbGxvYwMGc2hhMjU2BAxzaGEyNTZfYmxvY2sFDHNoYTI1Nl9maW5hbAYLaG1hY19zaGEyNTYHDGhtYWMyNTZfaW5pdAgNaG1hYzI1Nl9maW5hbAkGc2hhNTEyCgxzaGE1MTJfYmxvY2sLDHNoYTUxMl9maW5hbAwMaG1hYzUxMl9zaXplDQxobWFjNTEyX2luaXQODmhtYWM1MTJfdXBkYXRlDw1obWFjNTEyX2ZpbmFsEAtobWFjX3NoYTUxMhELaGtkZl9zaGE1MTISCHNoYWtlMjU2EwZzcG9uZ2UUB2tlY2Nha2YVCHNoYWtlMTI4FghzaGEzXzI1NhcIc2hhM181MTIYBnhjX2VuYxkJaGNoYWNoYTIwGgpjaGFjaGFfeG9yGwhhZWFkX21hYxwLY2hhY2hhX2NvcmUdC3BvbHlfYmxvY2tzHgZ4Y19kZWMfCGFyZ29uMmlkIAtiMl9jb21wcmVzcyEIYjJfZmluYWwiCmZpbGxfYmxvY2sjBnNjcnlwdCQMcGJrZGYyXzI1Nl8xJQhibG9ja21peAcSAQAPX19zdGFja19wb2ludGVyCQoBAAcucm9kYXRhADgJcHJvZHVjZXJzAQxwcm9jZXNzZWQtYnkBDFVidW50dSBjbGFuZxExOC4xLjMgKDF1YnVudHUxKQA5D3RhcmdldF9mZWF0dXJlcwMrC2J1bGstbWVtb3J5Kw9tdXRhYmxlLWdsb2JhbHMrCHNpZ24tZXh0";

  // src/core.js
  var TE = new TextEncoder();
  var TD = new TextDecoder("utf-8", { fatal: true });
  var TropfenError = class extends Error {
    constructor(msg, kind = "decode") {
      super(msg);
      this.kind = kind;
    }
  };
  var MOD = null;
  var SMALL = null;
  async function initCore(wasmBytes) {
    if (MOD) return;
    MOD = await WebAssembly.compile(wasmBytes);
    SMALL = new WebAssembly.Instance(MOD, {}).exports;
  }
  function inst() {
    return new WebAssembly.Instance(MOD, {}).exports;
  }
  function call(X, fn) {
    const mark = X.tmark();
    const mem = () => new Uint8Array(X.memory.buffer);
    const io = {
      put(b) {
        const p = X.talloc(b.length || 1);
        if (!p) throw new Error("Arbeitsspeicher reicht nicht");
        mem().set(b, p);
        return p;
      },
      out(n) {
        const p = X.talloc(n || 1);
        if (!p) throw new Error("Arbeitsspeicher reicht nicht");
        return p;
      },
      get(p, n) {
        return mem().slice(p, p + n);
      },
      wipe(p, n) {
        mem().fill(0, p, p + n);
      }
    };
    try {
      return fn(io);
    } finally {
      X.treset(mark);
    }
  }
  var cat = (...a) => {
    let n = 0;
    for (const x of a) n += x.length;
    const o = new Uint8Array(n);
    let i = 0;
    for (const x of a) {
      o.set(x, i);
      i += x.length;
    }
    return o;
  };
  var utf8 = (s) => TE.encode(s);
  var fromUtf8 = (b) => TD.decode(b);
  var hex = (b) => Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
  var unhex = (s) => Uint8Array.from(s.match(/../g) || [], (h2) => parseInt(h2, 16));
  function randomBytes(n) {
    const b = new Uint8Array(n);
    for (let i = 0; i < n; i += 65536) crypto.getRandomValues(b.subarray(i, i + 65536));
    return b;
  }
  function randbelowSecure(n) {
    const lim = 4294967296 - 4294967296 % n, b = new Uint32Array(1);
    for (; ; ) {
      crypto.getRandomValues(b);
      if (b[0] < lim) return b[0] % n;
    }
  }
  var u32be = (v) => Uint8Array.of(v >>> 24, v >>> 16 & 255, v >>> 8 & 255, v & 255);
  function u64be(v) {
    const b = new Uint8Array(8);
    new DataView(b.buffer).setBigUint64(0, BigInt(v));
    return b;
  }
  var xor = (a, b) => {
    const o = new Uint8Array(a.length);
    for (let i = 0; i < a.length; i++) o[i] = a[i] ^ b[i];
    return o;
  };
  var eq = (a, b) => {
    if (a.length !== b.length) return false;
    let d = 0;
    for (let i = 0; i < a.length; i++) d |= a[i] ^ b[i];
    return d === 0;
  };
  var sha256 = (d) => call(SMALL, (io) => {
    const o = io.out(32);
    SMALL.sha256(io.put(d), d.length, o);
    return io.get(o, 32);
  });
  var sha512 = (d) => call(SMALL, (io) => {
    const o = io.out(64);
    SMALL.sha512(io.put(d), d.length, o);
    return io.get(o, 64);
  });
  var hmac512 = (k, m) => call(SMALL, (io) => {
    const o = io.out(64);
    SMALL.hmac_sha512(io.put(k), k.length, io.put(m), m.length, o);
    return io.get(o, 64);
  });
  var hmac256 = (k, m) => call(SMALL, (io) => {
    const o = io.out(32);
    SMALL.hmac_sha256(io.put(k), k.length, io.put(m), m.length, o);
    return io.get(o, 32);
  });
  var hkdf512 = (ikm, salt, info, n) => call(SMALL, (io) => {
    const o = io.out(n);
    SMALL.hkdf_sha512(io.put(ikm), ikm.length, io.put(salt), salt.length, io.put(info), info.length, o, n);
    return io.get(o, n);
  });
  var shake256 = (d, n) => call(SMALL, (io) => {
    const o = io.out(n);
    SMALL.shake256(io.put(d), d.length, o, n);
    return io.get(o, n);
  });
  var shake128 = (d, n) => call(SMALL, (io) => {
    const o = io.out(n);
    SMALL.shake128(io.put(d), d.length, o, n);
    return io.get(o, n);
  });
  var sha3_256 = (d) => call(SMALL, (io) => {
    const o = io.out(32);
    SMALL.sha3_256(io.put(d), d.length, o);
    return io.get(o, 32);
  });
  var sha3_512 = (d) => call(SMALL, (io) => {
    const o = io.out(64);
    SMALL.sha3_512(io.put(d), d.length, o);
    return io.get(o, 64);
  });
  var xcEnc = (m, aad, nonce, key3) => call(SMALL, (io) => {
    const o = io.out(m.length + 16);
    SMALL.xc_enc(io.put(m), m.length, io.put(aad), aad.length, io.put(nonce), io.put(key3), o);
    return io.get(o, m.length + 16);
  });
  var xcDec = (c, aad, nonce, key3) => call(SMALL, (io) => {
    if (c.length < 16) return null;
    const o = io.out(c.length - 16);
    const r = SMALL.xc_dec(io.put(c), c.length, io.put(aad), aad.length, io.put(nonce), io.put(key3), o);
    return r === 0 ? io.get(o, c.length - 16) : null;
  });
  var Hmac512 = class {
    constructor(key3) {
      this.X = SMALL;
      this.ctx = new Uint8Array(0);
      call(SMALL, (io) => {
        const c = io.out(SMALL.hmac512_size());
        SMALL.hmac512_init(c, io.put(key3), key3.length);
        this.ctx = io.get(c, SMALL.hmac512_size());
      });
    }
    update(d) {
      call(SMALL, (io) => {
        const c = io.put(this.ctx);
        SMALL.hmac512_update(c, io.put(d), d.length);
        this.ctx = io.get(c, this.ctx.length);
      });
      return this;
    }
    digest() {
      return call(SMALL, (io) => {
        const c = io.put(this.ctx), o = io.out(64);
        SMALL.hmac512_final(c, o);
        return io.get(o, 64);
      });
    }
  };
  function argon2id(pw2, salt, t, m, p, n) {
    const X = inst();
    return call(X, (io) => {
      const o = io.out(n);
      const r = X.argon2id(io.put(pw2), pw2.length, io.put(salt), salt.length, t, m, p, o, n);
      if (r !== 0) throw new TropfenError(`Argon2id (${m >> 10} MiB) braucht mehr freien Arbeitsspeicher.`, "mem");
      return io.get(o, n);
    });
  }
  function scrypt(pw2, salt, N, r, p, n) {
    const X = inst();
    return call(X, (io) => {
      const o = io.out(n);
      const rc = X.scrypt(io.put(pw2), pw2.length, io.put(salt), salt.length, N, r, p, o, n);
      if (rc !== 0) throw new TropfenError("scrypt braucht mehr freien Arbeitsspeicher.", "mem");
      return io.get(o, n);
    });
  }
  async function aesCtr(key3, iv16, data) {
    const k = await crypto.subtle.importKey("raw", key3, "AES-CTR", false, ["encrypt"]);
    return new Uint8Array(await crypto.subtle.encrypt({ name: "AES-CTR", counter: iv16, length: 128 }, k, data));
  }
  function lp(...parts) {
    return cat(...parts.flatMap((p) => [u32be(p.length), p]));
  }
  var nfkc = (s) => utf8((s || "").normalize("NFKC"));
  var KeyStream = class {
    constructor(key3, label = "") {
      this.prefix = cat(utf8("Tropfen3/KeyStream|"), lp(utf8(label), key3));
      this.ctr = 0;
      this.buf = new Uint8Array(0);
      this.pos = 0;
    }
    take(n) {
      while (this.buf.length - this.pos < n) {
        const blk = shake256(cat(this.prefix, u64be(this.ctr)), 272);
        this.ctr++;
        this.buf = cat(this.buf.subarray(this.pos), blk);
        this.pos = 0;
      }
      const o = this.buf.subarray(this.pos, this.pos + n);
      this.pos += n;
      return o;
    }
    randbelow(n) {
      const lim = 4294967296 - 4294967296 % n;
      for (; ; ) {
        const b = this.take(4);
        const v = (b[0] << 24 | b[1] << 16 | b[2] << 8 | b[3]) >>> 0;
        if (v < lim) return v % n;
      }
    }
    shuffle(x) {
      for (let i = x.length - 1; i > 0; i--) {
        const j = this.randbelow(i + 1);
        const t = x[i];
        x[i] = x[j];
        x[j] = t;
      }
    }
  };
  var KDF_ROOT_A2 = [2, 128e3, 4];
  var KDF_ROOT_SCRYPT = [1 << 17, 8, 1];
  var KDF_S3_A2 = [4, 327680, 4];
  var KDF_S3_SCRYPT = [1 << 17, 8, 1];
  function kdfChain(secret, salt, label, a2, sc) {
    const a = argon2id(lp(label, secret), salt, a2[0], a2[1], a2[2], 64);
    const s = scrypt(lp(label, a, secret), salt, sc[0], sc[1], sc[2], 64);
    return hkdf512(cat(a, s), salt, cat(utf8("Tropfen3/kdf|"), label), 64);
  }
  var ROOTS = /* @__PURE__ */ new Map();
  function kdfRoot(stage, master) {
    const ck = stage + "\0" + master;
    if (ROOTS.has(ck)) return ROOTS.get(ck);
    const label = utf8("Tropfen3/" + stage);
    const r = kdfChain(nfkc(master), sha256(cat(label, utf8("/salt"))).slice(0, 16), label, KDF_ROOT_A2, KDF_ROOT_SCRYPT);
    if (ROOTS.size > 32) ROOTS.delete(ROOTS.keys().next().value);
    ROOTS.set(ck, r);
    return r;
  }
  function forgetKeys() {
    ROOTS.clear();
    S3KEYS.clear();
    S1CACHE.clear();
  }
  function parseExtra(text) {
    if (!text) return null;
    const t = text.trim();
    for (const pre of ["hex:", "datei:"]) {
      if (t.toLowerCase().startsWith(pre)) {
        const body = t.slice(pre.length).replace(/\s+/g, "");
        if (/[^0-9a-fA-F]/.test(body)) throw new TropfenError(`Zusatzschlüssel: nach „${pre}“ dürfen nur Hex-Zeichen (0–9, a–f) folgen.`, "input");
        if (body.length !== 128) throw new TropfenError(`Zusatzschlüssel: nach „${pre}“ müssen genau 128 Hex-Zeichen (64 Byte) folgen, gefunden: ${body.length}.`, "input");
        return unhex(body);
      }
    }
    return sha512(cat(utf8("Tropfen3/S3/zusatz|"), nfkc(text)));
  }
  function s3Secret(m3, extra) {
    return sha512(cat(utf8("Tropfen3/S3/secret|"), lp(nfkc(m3), extra ? cat(Uint8Array.of(1), extra) : Uint8Array.of(0))));
  }
  var Q32 = "qwertzuiopasdfghjklyxcvbnm234567";
  var Q32D = new Map(Array.from(Q32, (c, i) => [c, i]));
  function b32Encode(data) {
    const n = data.length * 8;
    if (!n) return "";
    const nchars = Math.ceil(n / 5);
    let out = "", acc = 0, bits = 0;
    for (const b of data) {
      acc = acc << 8 | b;
      bits += 8;
      while (bits >= 5) {
        bits -= 5;
        out += Q32[acc >>> bits & 31];
      }
      acc &= (1 << bits) - 1;
    }
    if (bits) out += Q32[acc << 5 - bits & 31];
    if (out.length !== nchars) throw new Error("b32");
    return out;
  }
  function b32Decode(s, stripForeign = true) {
    const vals = [];
    for (const ch of s) {
      const v = Q32D.get(ch);
      if (v !== void 0) vals.push(v);
      else if (/\s/u.test(ch) || stripForeign) continue;
      else throw new TropfenError(`Ungültiges QWERTZ32-Zeichen: ${ch}`);
    }
    const nbytes = Math.floor(vals.length * 5 / 8), out = new Uint8Array(nbytes);
    let acc = 0, bits = 0, k = 0;
    for (const v of vals) {
      acc = acc << 5 | v;
      bits += 5;
      if (bits >= 8) {
        bits -= 8;
        if (k < nbytes) out[k++] = acc >>> bits & 255;
      }
      acc &= (1 << bits) - 1;
    }
    return out;
  }
  var SHIFT = "⇧";
  var LOWER_MAP = {
    a: "⚘",
    b: "⚱",
    c: "⚚",
    d: "⚗",
    e: "⚓",
    f: "⚿",
    g: "⚖",
    h: "⚛",
    i: "✧",
    j: "✲",
    k: "⚑",
    l: "✶",
    m: "⚡",
    n: "✷",
    o: "⟁",
    p: "✺",
    q: "✹",
    r: "✵",
    s: "𓂀",
    t: "◇",
    u: "✦",
    v: "⬤",
    w: "⬥",
    x: "⬣",
    y: "◌",
    z: "◆"
  };
  var EXTRA_MAP = { "ä": "🜁", "ö": "🜄", "ü": "🜆", "ß": "𝔖" };
  var DIGIT_MAP = { 0: "⓿", 1: "①", 2: "②", 3: "③", 4: "④", 5: "⑤", 6: "⑥", 7: "⑦", 8: "⑧", 9: "⑨" };
  var ENCODE_LET = new Map([...Object.entries(LOWER_MAP), ...Object.entries(EXTRA_MAP)]);
  var DECODE_LET = new Map([...ENCODE_LET].map(([k, v]) => [v, k]));
  var DIGITS = new Map(Object.entries(DIGIT_MAP));
  var DECODE_DIG = new Map([...DIGITS].map(([k, v]) => [v, k]));
  var LETTER_ALPHA = [...ENCODE_LET.values()];
  var DIGIT_ALPHA = [...DIGITS.values()];
  var QWERTZ = Array.from("qwertzuiopasdfghjklyxcvbnm");
  var RESERVED = /* @__PURE__ */ new Set([SHIFT, ...DECODE_LET.keys(), ...DECODE_DIG.keys()]);
  var LETTER_SYMS = new Set(LETTER_ALPHA);
  var isAsciiLetter = (c) => c.length === 1 && (c >= "a" && c <= "z" || c >= "A" && c <= "Z");
  var isAsciiUpper = (c) => c.length === 1 && c >= "A" && c <= "Z";
  var upper1 = (c) => c === "ß" ? "ẞ" : c.toUpperCase();
  var mod26 = (x) => (x % 26 + 26) % 26;
  function lexEncode(text) {
    const cps = Array.from(text);
    const bad = [...new Set(cps.filter((c) => RESERVED.has(c)))].sort();
    if (bad.length) throw new TropfenError("Der Text enthält reservierte Tropfen-Symbole, die beim Decodieren nicht von verschlüsselten Zeichen unterscheidbar wären: " + bad.join(" "), "input");
    let out = "";
    for (const ch of cps) {
      const lo = ch.toLowerCase();
      if (ENCODE_LET.has(lo)) {
        if (ch === lo) out += ENCODE_LET.get(lo);
        else if (ch === upper1(lo)) out += SHIFT + ENCODE_LET.get(lo);
        else out += ch;
      } else if (DIGITS.has(ch)) out += DIGITS.get(ch);
      else out += ch;
    }
    return out;
  }
  function lexDecode(code) {
    const c = Array.from(code);
    let out = "";
    for (let i = 0; i < c.length; ) {
      if (c[i] === SHIFT && i + 1 < c.length && DECODE_LET.has(c[i + 1])) {
        out += upper1(DECODE_LET.get(c[i + 1]));
        i += 2;
        continue;
      }
      out += DECODE_LET.get(c[i]) ?? DECODE_DIG.get(c[i]) ?? c[i];
      i++;
    }
    return out;
  }
  function calDayFrom(kal) {
    if (!kal || !kal.aktiv) return 0;
    const s = (kal.datum || "").trim();
    let m = s.match(/^(\d{4})-(\d{2})-(\d{2})(?:\s+\d{1,2}:\d{2}(?::\d{2})?)?$/), y, mo, d;
    if (m) {
      y = +m[1];
      mo = +m[2];
      d = +m[3];
    } else if (m = s.match(/^(\d{1,2})\.(\d{1,2})\.(\d{4})(?:\s+\d{1,2}:\d{2}(?::\d{2})?)?$/)) {
      y = +m[3];
      mo = +m[2];
      d = +m[1];
    } else throw new TropfenError("Kalender ist aktiv, aber das Datum ist nicht lesbar (YYYY-MM-DD oder DD.MM.YYYY).", "input");
    const t = Date.UTC(y, mo - 1, d), dt = new Date(t);
    if (dt.getUTCFullYear() !== y || dt.getUTCMonth() !== mo - 1 || dt.getUTCDate() !== d) throw new TropfenError("Kalender: ungültiges Datum.", "input");
    return Math.round(t / 864e5) + 719163;
  }
  function splitLetterChunks(cps) {
    const res = [];
    let buf = [], isL = null;
    for (const ch of cps) {
      const cur = isAsciiLetter(ch);
      if (isL === null) isL = cur;
      if (cur === isL) buf.push(ch);
      else {
        res.push([isL, buf]);
        buf = [ch];
        isL = cur;
      }
    }
    if (buf.length) res.push([isL, buf]);
    return res;
  }
  function chunkToPairs(seg) {
    const res = [];
    for (let i = 0; i + 1 < seg.length; i += 2) res.push([seg[i].toLowerCase(), seg[i + 1].toLowerCase(), isAsciiUpper(seg[i]), isAsciiUpper(seg[i + 1])]);
    if (seg.length % 2) res.push([seg[seg.length - 1].toLowerCase(), null, isAsciiUpper(seg[seg.length - 1]), false]);
    return res;
  }
  function pairsToText(pairs) {
    let o = "";
    for (const [a, b, au, bu] of pairs) {
      o += au ? a.toUpperCase() : a;
      if (b !== null) o += bu ? b.toUpperCase() : b;
    }
    return o;
  }
  var S1_CONTEXT = utf8("Tropfen3/S1");
  var S1CACHE = /* @__PURE__ */ new Map();
  var S1Keys = class {
    constructor(root, day) {
      const sub = (lab) => hkdf512(root, S1_CONTEXT, lp(S1_CONTEXT, utf8(lab), utf8(String(day))), 32);
      this.day = day;
      const ks = new KeyStream(sub("1b-perm"));
      const L = LETTER_ALPHA.slice();
      ks.shuffle(L);
      const D = DIGIT_ALPHA.slice();
      ks.shuffle(D);
      this.permEnc = new Map([...LETTER_ALPHA.map((s, i) => [s, L[i]]), ...DIGIT_ALPHA.map((s, i) => [s, D[i]])]);
      this.permDec = new Map([...this.permEnc].map(([k, v]) => [v, k]));
      const shift = day % 26;
      this.alph = QWERTZ.slice(shift).concat(QWERTZ.slice(0, shift));
      this.L2I = new Map(this.alph.map((c, i) => [c, i]));
      const dg = [];
      for (const a of this.alph) for (const b of this.alph) dg.push(a + b);
      new KeyStream(sub("1c-digraph")).shuffle(dg);
      this.digEnc = new Map(LETTER_ALPHA.concat(DIGIT_ALPHA).map((s, i) => [s, dg[i]]));
      this.digDec = new Map([...this.digEnc].map(([k, v]) => [v, k]));
      const kf = new KeyStream(sub("1d-feistel"));
      this.F = [];
      for (let r = 0; r < 10; r++) {
        const row = [];
        for (let i = 0; i < 26; i++) row.push(kf.randbelow(26));
        this.F.push(row);
      }
      this.kTrans = sub("1d-transpo");
      this.kMask = sub("1d-mask");
    }
  };
  function s1Keys(root, day) {
    const ck = hex(root) + ":" + day;
    if (!S1CACHE.has(ck)) {
      if (S1CACHE.size > 16) S1CACHE.delete(S1CACHE.keys().next().value);
      S1CACHE.set(ck, new S1Keys(root, day));
    }
    return S1CACHE.get(ck);
  }
  function digraphApply(cps, enc2) {
    let out = "";
    for (let i = 0; i < cps.length; ) {
      const c = cps[i];
      if (c === SHIFT && i + 1 < cps.length && LETTER_SYMS.has(cps[i + 1])) {
        const p = enc2.get(cps[i + 1]);
        out += p[0].toUpperCase() + p[1];
        i += 2;
        continue;
      }
      out += enc2.get(c) ?? c;
      i++;
    }
    return out;
  }
  function digraphRevert(cps, dec2, strict) {
    let out = "";
    for (let i = 0; i < cps.length; ) {
      const ch = cps[i];
      if (isAsciiLetter(ch)) {
        if (i + 1 < cps.length && isAsciiLetter(cps[i + 1])) {
          const sym = dec2.get((ch + cps[i + 1]).toLowerCase());
          if (sym !== void 0 && !isAsciiUpper(cps[i + 1]) && !(isAsciiUpper(ch) && !LETTER_SYMS.has(sym))) {
            if (isAsciiUpper(ch)) out += SHIFT;
            out += sym;
            i += 2;
            continue;
          }
        }
        if (strict) throw new TropfenError("1c: ungültiger Digraph", "integrity");
      }
      out += ch;
      i++;
    }
    return out;
  }
  function transpoLayout(n, ks) {
    const cols = 5 + ks.randbelow(8), rows = Math.ceil(n / cols), full = n % cols || cols;
    const perm = Array.from({ length: cols }, (_, i) => i);
    ks.shuffle(perm);
    const heights = Array.from({ length: cols }, (_, c) => c < full ? rows : rows - 1);
    return { cols, rows, full, perm, heights };
  }
  function d1Apply(text, K) {
    const { alph, L2I, F } = K;
    let out = "", ci = 0;
    for (const [isL, seg] of splitLetterChunks(Array.from(text))) {
      if (!isL) {
        out += seg.join("");
        continue;
      }
      let real = [];
      const tail = [];
      for (const [a, b, au, bu] of chunkToPairs(seg)) {
        if (b === null) {
          tail.push([a, b, au, bu]);
          continue;
        }
        let L = L2I.get(a), R = L2I.get(b);
        for (const Fr of F) {
          const t = R;
          R = (L + Fr[R]) % 26;
          L = t;
        }
        real.push([alph[L], alph[R], au, bu]);
      }
      const n = real.length;
      if (n) {
        const { cols, perm, heights } = transpoLayout(n, new KeyStream(K.kTrans, `chunk=${ci}|n=${n}`));
        const r2 = [];
        for (const c of perm) for (let r = 0; r < heights[c]; r++) r2.push(real[r * cols + c]);
        real = r2;
      }
      const ks = new KeyStream(K.kMask, `chunk=${ci}`), exp = [];
      for (const [a, b, au] of real) {
        const k = ks.randbelow(2) ? 3 : 2, mA = ks.randbelow(26), mB = ks.randbelow(26);
        exp.push([alph[(L2I.get(a) + mA) % 26], alph[(L2I.get(b) + mB) % 26], au, k === 3]);
        for (let j = 1; j < k; j++) {
          const x = alph[ks.randbelow(26)], y = alph[ks.randbelow(26)];
          exp.push([x, y, false, false]);
        }
      }
      out += pairsToText(exp.concat(tail));
      ci++;
    }
    return out;
  }
  function d1Revert(text, K, strict) {
    const { alph, L2I, F } = K;
    let out = "", ci = 0;
    for (const [isL, seg] of splitLetterChunks(Array.from(text))) {
      if (!isL) {
        out += seg.join("");
        continue;
      }
      const pairs = chunkToPairs(seg), ks = new KeyStream(K.kMask, `chunk=${ci}`);
      let rec = [];
      const tail = [];
      for (let i = 0; i < pairs.length; ) {
        const [a, b, au, bu] = pairs[i];
        if (b === null) {
          tail.push(pairs[i]);
          i++;
          continue;
        }
        const kks = ks.randbelow(2) ? 3 : 2, k = bu ? 3 : 2, mA = ks.randbelow(26), mB = ks.randbelow(26);
        rec.push([alph[mod26(L2I.get(a) - mA)], alph[mod26(L2I.get(b) - mB)], au, false]);
        if (strict) {
          const fill2 = pairs.slice(i + 1, i + k);
          if (k !== kks || fill2.length !== k - 1 || fill2.some((p) => p[1] === null || p[2] || p[3])) throw new TropfenError("1d: Struktur passt nicht", "integrity");
        }
        for (let j = 1; j < k; j++) {
          ks.randbelow(26);
          ks.randbelow(26);
        }
        i += k;
      }
      if (strict && tail.length) throw new TropfenError("1d: unerwartetes Restzeichen", "integrity");
      const n = rec.length;
      if (n) {
        const { cols, rows, full, perm, heights } = transpoLayout(n, new KeyStream(K.kTrans, `chunk=${ci}|n=${n}`));
        const columns = new Array(cols);
        let pos = 0;
        for (const c of perm) {
          columns[c] = rec.slice(pos, pos + heights[c]);
          pos += heights[c];
        }
        const r2 = [];
        for (let r = 0; r < rows; r++) for (let c = 0; c < (r < rows - 1 ? cols : full); c++) r2.push(columns[c][r]);
        rec = r2;
      }
      const fin = [];
      for (const [a, b, au] of rec) {
        let L = L2I.get(a), R = L2I.get(b);
        for (let r = F.length - 1; r >= 0; r--) {
          const t = L;
          L = mod26(R - F[r][L]);
          R = t;
        }
        fin.push([alph[L], alph[R], au, false]);
      }
      out += pairsToText(fin.concat(tail));
      ci++;
    }
    return out;
  }
  function s1Encode(text, K) {
    let c = lexEncode(text);
    c = Array.from(c, (ch) => K.permEnc.get(ch) ?? ch);
    c = digraphApply(c, K.digEnc);
    return d1Apply(c, K);
  }
  function s1Decode(code, K, strict = false) {
    let c = d1Revert(code, K, strict);
    c = digraphRevert(Array.from(c), K.digDec, strict);
    c = Array.from(c, (ch) => K.permDec.get(ch) ?? ch).join("");
    return lexDecode(c);
  }
  var S2_CONTEXT = utf8("Tropfen3/S2|XChaCha20-Poly1305|HKDF-SHA512(Wurzel,Nonce)");
  var s2Key = (root2, nonce) => hkdf512(root2, nonce, cat(S2_CONTEXT, utf8("|msg")), 32);
  function s2Seal(c1, root2) {
    const nonce = randomBytes(24), pad = 8 + randbelowSecure(57);
    const payload = cat(Uint8Array.of(3, pad), randomBytes(pad), utf8(c1));
    return cat(nonce, xcEnc(payload, S2_CONTEXT, nonce, s2Key(root2, nonce)));
  }
  function s2Open(raw, root2) {
    if (raw.length < 24 + 16 + 2) throw new TropfenError("S2: zu kurz");
    const nonce = raw.subarray(0, 24);
    const m = xcDec(raw.subarray(24), S2_CONTEXT, nonce, s2Key(root2, nonce));
    if (!m) throw new TropfenError("S2: Prüfung fehlgeschlagen – Master S2 falsch oder Text beschädigt.", "auth");
    if (m[0] !== 3 || m.length < 2 + m[1]) throw new TropfenError("S2: unbekanntes Innenformat");
    try {
      return fromUtf8(m.subarray(2 + m[1]));
    } catch {
      throw new TropfenError("S2: Innenformat ungültig (UTF-8)");
    }
  }
  var S3_CONTEXT = utf8("Tropfen3/S3|Argon2id(t=4,m=320MiB,p=4)+scrypt(N=2^17,r=8)|HKDF-SHA512|SHAKE256>XChaCha20-Poly1305>AES-256-CTR|HMAC-SHA512-256");
  var S3_HEAD = 152;
  var S3KEYS = /* @__PURE__ */ new Map();
  function kdfS3(secret, salt) {
    const ck = hex(secret) + hex(salt);
    if (S3KEYS.has(ck)) return S3KEYS.get(ck);
    const okm = kdfChain(secret, salt, utf8("Tropfen3/S3"), KDF_S3_A2, KDF_S3_SCRYPT);
    const k = (lab, n) => hkdf512(okm, salt, cat(S3_CONTEXT, utf8("|" + lab)), n);
    const r = { aead: k("aead", 32), shake: k("shake", 32), aes: k("aes", 32), mac: k("mac", 64) };
    if (S3KEYS.size > 16) S3KEYS.delete(S3KEYS.keys().next().value);
    S3KEYS.set(ck, r);
    return r;
  }
  var s3FormatOk = (n) => n >= S3_HEAD + 16 + 256 && (n - S3_HEAD - 16) % 256 === 0;
  function popcnt(x) {
    let c = 0;
    while (x) {
      c += x & 1;
      x >>= 1;
    }
    return c;
  }
  function s3Salt(raw) {
    const a = raw.subarray(0, 32), b = raw.subarray(32, 64), c = raw.subarray(64, 96), s = new Uint8Array(32);
    let diff = 0;
    for (let i = 0; i < 32; i++) {
      s[i] = a[i] & b[i] | a[i] & c[i] | b[i] & c[i];
      diff += popcnt(a[i] ^ b[i]) + popcnt(a[i] ^ c[i]) + popcnt(b[i] ^ c[i]);
    }
    return { salt: s, diff };
  }
  var s3Stream = (kShake, nonce, n) => shake256(cat(utf8("Tropfen3/S3/shake|"), kShake, nonce), n);
  async function s3Seal(inner, secret) {
    const salt = randomBytes(32), nonce = randomBytes(24), K = kdfS3(secret, salt);
    let body = cat(utf8("T3"), u32be(inner.length), inner);
    body = cat(body, new Uint8Array((256 - body.length % 256) % 256));
    const c1 = xor(body, s3Stream(K.shake, nonce, body.length));
    const c2 = xcEnc(c1, cat(S3_CONTEXT, salt), nonce, K.aead);
    const c3 = await aesCtr(K.aes, nonce.subarray(0, 16), c2);
    const tag2 = hmac512(K.mac, cat(S3_CONTEXT, salt, nonce, c3)).subarray(0, 32);
    const raw = cat(salt, salt, salt, nonce, tag2, c3);
    const back = await s3Open(raw, secret);
    if (!eq(back, inner)) throw new Error("S3: interner Selbsttest fehlgeschlagen.");
    return raw;
  }
  async function s3Open(raw, secret) {
    if (!s3FormatOk(raw.length)) throw new TropfenError("S3: Die Länge passt zu keinem S3-Text.");
    const { salt, diff } = s3Salt(raw);
    if (diff > 96) throw new TropfenError("S3: Salt-Kopien widersprechen sich (kein S3-Text oder stark beschädigt).");
    const nonce = raw.subarray(96, 120), tag2 = raw.subarray(120, 152), c3 = raw.subarray(152);
    const K = kdfS3(secret, salt);
    const exp = hmac512(K.mac, cat(S3_CONTEXT, salt, nonce, c3)).subarray(0, 32);
    if (!eq(exp, tag2)) throw new TropfenError("S3: Prüfsumme (HMAC-SHA-512) passt nicht – Master S3 oder Zusatzschlüssel falsch, oder der Text wurde verändert.", "auth");
    const c1 = xcDec(await aesCtr(K.aes, nonce.subarray(0, 16), c3), cat(S3_CONTEXT, salt), nonce, K.aead);
    if (!c1) throw new TropfenError("S3: HMAC stimmt, aber Poly1305 nicht – Daten gezielt manipuliert?", "auth");
    const body = xor(c1, s3Stream(K.shake, nonce, c1.length));
    const n = (body[2] << 24 | body[3] << 16 | body[4] << 8 | body[5]) >>> 0;
    if (body[0] !== 84 || body[1] !== 51 || 6 + n > body.length || body.subarray(6 + n).some((x) => x)) throw new TropfenError("S3: Innenformat ungültig.");
    return body.slice(6, 6 + n);
  }
  function fingerprint(kr) {
    const ex = parseExtra(kr.s3_zusatzschluessel || "");
    const h2 = hex(sha256(cat(utf8("Tropfen3/fingerprint|"), lp(nfkc(kr.s1_master), nfkc(kr.s2_master), nfkc(kr.s3_master), ex || new Uint8Array(0)))));
    return [0, 4, 8, 12].map((i) => h2.slice(i, i + 4).toUpperCase()).join("-");
  }
  function pyStr(s) {
    return JSON.stringify(s);
  }
  function pyDump(v, indent, lvl = 0, sortKeys = false) {
    if (v === null || v === void 0) return "null";
    if (v === true) return "true";
    if (v === false) return "false";
    if (typeof v === "number") return Number.isInteger(v) ? String(v) : String(v);
    if (typeof v === "string") return pyStr(v);
    const ind = indent == null ? "" : "\n" + " ".repeat(indent * (lvl + 1)), end = indent == null ? "" : "\n" + " ".repeat(indent * lvl);
    const sep = indent == null ? sortKeys ? "," : ", " : ",";
    if (Array.isArray(v)) return v.length ? "[" + v.map((x) => ind + pyDump(x, indent, lvl + 1, sortKeys)).join(sep) + end + "]" : "[]";
    let keys = Object.keys(v);
    if (sortKeys) keys = keys.sort();
    const kv = indent == null && sortKeys ? ":" : ": ";
    return keys.length ? "{" + keys.map((k) => ind + pyStr(k) + kv + pyDump(v[k], indent, lvl + 1, sortKeys)).join(sep) + end + "}" : "{}";
  }
  function bundleChecksum(d) {
    const body = {};
    for (const k of Object.keys(d)) if (k !== "pruefsumme") body[k] = d[k];
    return hex(sha256(cat(utf8("Tropfen3/bundle|"), utf8(pyDump(body, null, 0, true))))).slice(0, 16);
  }
  function isoNow() {
    const d = /* @__PURE__ */ new Date(), p = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
  }
  function bundleToJson(kr) {
    const b = {
      format: "Tropfen-Schluesselbund",
      version: 4,
      erstellt: isoNow(),
      s1_master: kr.s1_master,
      s2_master: kr.s2_master,
      s3_master: kr.s3_master,
      s3_zusatzschluessel: kr.s3_zusatzschluessel || "",
      kalender: kr.kalender ? { aktiv: !!kr.kalender.aktiv, datum: kr.kalender.datum || "" } : null,
      audio: null,
      fingerabdruck: fingerprint(kr)
    };
    if (kr.name) b.name = kr.name;
    b.pruefsumme = bundleChecksum(b);
    return pyDump(b, 2) + "\n";
  }
  function bundleParse(text, fallbackName = "") {
    let obj;
    try {
      obj = JSON.parse(text.replace(/^﻿/, ""));
    } catch (e) {
      throw new TropfenError("Schlüsselbund ist kein gültiges JSON.", "input");
    }
    if (!obj || typeof obj !== "object" || obj.format !== "Tropfen-Schluesselbund") throw new TropfenError("Das ist kein Tropfen-Schlüsselbund (Feld „format“ fehlt oder ist falsch).", "input");
    const need = (k, nul) => {
      if (!(k in obj)) throw new TropfenError(`Schlüsselbund unvollständig: Feld „${k}“ fehlt.`, "input");
      if (obj[k] === null && nul) return "";
      if (typeof obj[k] !== "string") throw new TropfenError(`Schlüsselbund: Feld „${k}“ muss Text sein.`, "input");
      return obj[k];
    };
    if (obj.version !== 3 && obj.version !== 4) throw new TropfenError(`Schlüsselbund-Version ${obj.version} wird nicht unterstützt (3 oder 4).`, "input");
    const kr = { s1_master: need("s1_master"), s2_master: need("s2_master") };
    if (obj.version === 3) {
      kr.s3_master = need("s3_passphrase");
      const ex = need("s3_zusatzschluessel", true);
      kr.s3_zusatzschluessel = ex ? "hex:" + ex : "";
    } else {
      kr.s3_master = need("s3_master");
      kr.s3_zusatzschluessel = need("s3_zusatzschluessel");
    }
    parseExtra(kr.s3_zusatzschluessel);
    const cal = obj.kalender;
    kr.kalender = null;
    if (cal != null) {
      if (typeof cal !== "object" || typeof cal.aktiv !== "boolean" || typeof cal.datum !== "string") throw new TropfenError("Schlüsselbund: „kalender“ ungültig.", "input");
      kr.kalender = { aktiv: cal.aktiv, datum: cal.datum };
      if (cal.aktiv) calDayFrom(kr.kalender);
    }
    kr.name = typeof obj.name === "string" && obj.name.trim() ? obj.name.trim().slice(0, 60) : fallbackName;
    kr.fingerabdruck = fingerprint(kr);
    kr.warn = obj.fingerabdruck && obj.fingerabdruck !== kr.fingerabdruck ? `Gespeicherter Fingerabdruck ${obj.fingerabdruck} ≠ berechneter ${kr.fingerabdruck}.` : null;
    return kr;
  }
  function outLength(c1, until) {
    if (until === 1) return c1.length;
    const s2 = 24 + 16 + 2 + 64 + utf8(c1).length;
    const raw = until === 3 ? S3_HEAD + 16 + 256 * Math.ceil((6 + s2) / 256) : s2;
    return Math.ceil(raw * 8 / 5);
  }
  function k1For(kr) {
    return s1Keys(kdfRoot("S1", kr.s1_master), calDayFrom(kr.kalender));
  }
  function s1Only(text, kr) {
    return s1Encode(text, k1For(kr));
  }
  async function encodeText(text, kr, until = 3) {
    if (!text) throw new TropfenError("Eingabe ist leer.", "input");
    const K1 = k1For(kr);
    const code = s1Encode(text, K1);
    if (s1Decode(code, K1, true) !== text) throw new Error("Selbsttest S1 fehlgeschlagen – der Text wäre nicht exakt wiederherstellbar.");
    if (until < 2) return code;
    const root2 = kdfRoot("S2", kr.s2_master);
    const raw2 = s2Seal(code, root2);
    if (s2Open(raw2, root2) !== code) throw new Error("Selbsttest S2 fehlgeschlagen.");
    const out = until === 3 ? await s3Seal(raw2, s3Secret(kr.s3_master, parseExtra(kr.s3_zusatzschluessel))) : raw2;
    return b32Encode(out);
  }
  function looksLikeQ32(s) {
    const t = (s || "").trim();
    if (t.length < 80 || /[A-Z]/.test(t)) return false;
    for (const c of t) if (!Q32D.has(c) && !/\s/.test(c)) return false;
    return /[2-7]/.test(t);
  }
  function guessStage(s) {
    if (!looksLikeQ32(s)) return 0;
    const raw = b32Decode(s.toLowerCase(), true);
    if (s3FormatOk(raw.length) && s3Salt(raw).diff <= 96) return 3;
    return raw.length >= 42 ? 2 : 0;
  }
  async function decodeText(s, kr, allowS1 = true) {
    const t = (s || "").trim();
    if (!t) throw new TropfenError("Eingabe ist leer.", "input");
    let err = null;
    if (looksLikeQ32(t)) {
      const raw = b32Decode(t.toLowerCase(), true);
      let inner = null, stage = 2;
      if (s3FormatOk(raw.length) && s3Salt(raw).diff <= 96) {
        try {
          inner = await s3Open(raw, s3Secret(kr.s3_master, parseExtra(kr.s3_zusatzschluessel)));
          stage = 3;
        } catch (e) {
          err = e;
        }
      }
      try {
        const c1 = s2Open(inner || raw, kdfRoot("S2", kr.s2_master));
        try {
          return { plain: s1Decode(c1, k1For(kr), true), stage };
        } catch {
          throw new TropfenError("S2 stimmt, aber S1 passt nicht – Master S1 oder Kalender falsch.", "auth");
        }
      } catch (e2) {
        if (!err || inner) err = e2;
      }
    }
    if (allowS1 && !looksLikeQ32(t)) {
      try {
        return { plain: s1Decode(s, k1For(kr), true), stage: 1 };
      } catch (e) {
        if (!err) err = new TropfenError("Passt zu keinem Schlüssel dieses Schlüsselbunds (S1/S2/S3).", "auth");
      }
    }
    throw err || new TropfenError("Kein Tropfen-Text.");
  }
  var FCTX = utf8("Tropfen3.4/Datei");
  var CHUNK = 1 << 20;
  var be64 = (i) => u64be(i);
  var aadFor = (hh, i, last) => cat(hh, be64(i), Uint8Array.of(last ? 1 : 0));
  function fileKeys(stage, kr, n2, salt3, n3) {
    const K = { stage, k2: hkdf512(kdfRoot("S2", kr.s2_master), n2, cat(FCTX, utf8("/S2")), 32) };
    if (stage === 3) {
      const b = kdfS3(s3Secret(kr.s3_master, parseExtra(kr.s3_zusatzschluessel)), salt3);
      const sub = (k, lab, n) => hkdf512(k, n3, cat(FCTX, utf8("/S3|" + lab)), n);
      K.aead = sub(b.aead, "aead", 32);
      K.shake = sub(b.shake, "shake", 32);
      K.aes = sub(b.aes, "aes", 32);
      K.mac = sub(b.mac, "mac", 64);
      K.n3 = n3;
    }
    return K;
  }
  async function sealBlock(K, n2, i, last, plain, hh) {
    let c = xcEnc(plain, aadFor(hh, i, last), cat(n2.subarray(0, 16), be64(i)), K.k2);
    if (K.stage === 3) {
      const ks = shake256(cat(K.shake, K.n3, be64(i)), c.length);
      const e = xcEnc(xor(c, ks), aadFor(hh, i, last), cat(K.n3.subarray(0, 16), be64(i)), K.aead);
      c = await aesCtr(K.aes, sha256(cat(K.n3, be64(i))).subarray(0, 16), e);
    }
    return c;
  }
  async function openBlock(K, n2, i, last, ct, hh) {
    if (K.stage === 3) {
      const e = await aesCtr(K.aes, sha256(cat(K.n3, be64(i))).subarray(0, 16), ct);
      const d = xcDec(e, aadFor(hh, i, last), cat(K.n3.subarray(0, 16), be64(i)), K.aead);
      if (!d) return null;
      ct = xor(d, shake256(cat(K.shake, K.n3, be64(i)), d.length));
    }
    return xcDec(ct, aadFor(hh, i, last), cat(n2.subarray(0, 16), be64(i)), K.k2);
  }
  async function streamAll(stream, input, limit) {
    const w = stream.writable.getWriter();
    w.write(input).catch(() => {
    });
    w.close().catch(() => {
    });
    const r = stream.readable.getReader(), parts = [];
    let n = 0;
    for (; ; ) {
      const { value, done } = await r.read();
      if (done) break;
      n += value.length;
      if (limit && n > limit) {
        r.cancel().catch(() => {
        });
        throw new TropfenError("Block zu groß (beschädigt).");
      }
      parts.push(value);
    }
    return cat(...parts);
  }
  var zlibCompress = (d) => streamAll(new CompressionStream("deflate"), d);
  var zlibDecompress = (d, limit) => streamAll(new DecompressionStream("deflate"), d, limit);
  var NO_ZIP = /\.(zip|7z|rar|gz|xz|bz2|zst|jpe?g|png|gif|webp|avif|heic|mp4|mkv|webm|mov|avi|m4v|mp3|ogg|opus|m4a|aac|flac|pdf|docx|xlsx|pptx|odt|apk|jar|trpf)$/i;
  async function encryptFile(data, name, stage, kr, opts = {}) {
    if (stage !== 2 && stage !== 3) throw new TropfenError("Dateien: Stufe 2 oder 3.", "input");
    let compress2 = opts.compress;
    if (compress2 == null) {
      compress2 = !NO_ZIP.test(name || "");
      if (compress2 && data.length) {
        const pr = data.subarray(0, 256 << 10);
        compress2 = (await zlibCompress(pr)).length < 0.9 * pr.length;
      } else compress2 = false;
    }
    const n2 = randomBytes(24), salt3 = stage === 3 ? randomBytes(32) : new Uint8Array(0), n3 = stage === 3 ? randomBytes(24) : new Uint8Array(0);
    const head = cat(utf8("TRPF"), Uint8Array.of(1, stage, compress2 ? 1 : 0, 0), u32be(CHUNK), n2, salt3, n3);
    const hh = sha512(cat(FCTX, utf8("/head|"), head)).subarray(0, 32);
    const K = fileKeys(stage, kr, n2, salt3, n3);
    const meta = { name: (name || "datei.bin").split(/[\\/]/).pop(), size: data.length, mtime: Math.floor((opts.mtime ?? Date.now()) / 1e3), typ: opts.typ || "", komprimiert: !!compress2 };
    if (opts.metaExtra) Object.assign(meta, opts.metaExtra);
    let mb = utf8(pyDump(meta, null));
    mb = cat(mb, new Uint8Array((64 - mb.length % 64) % 64).fill(32));
    if (mb.length > 64 << 10) throw new TropfenError("Datei: Metadaten zu groß.", "input");
    const mac = stage === 3 ? new Hmac512(K.mac).update(cat(FCTX, utf8("/mac|"), head)) : null;
    const out = [head];
    const put = async (i2, last, plain) => {
      const c = await sealBlock(K, n2, i2, last, plain, hh);
      const rec = cat(u32be(c.length), c);
      out.push(rec);
      if (mac) mac.update(rec);
    };
    const nblk = Math.ceil(data.length / CHUNK);
    await put(0, nblk === 0, mb);
    let i = 1;
    for (let off = 0; off < data.length; off += CHUNK, i++) {
      const cur = data.subarray(off, off + CHUNK);
      await put(i, off + CHUNK >= data.length, compress2 ? await zlibCompress(cur) : cur);
      opts.onProgress && opts.onProgress(Math.min(1, (off + cur.length) / data.length));
    }
    const end = u32be(0);
    out.push(end);
    if (mac) {
      mac.update(cat(end, be64(i)));
      out.push(mac.digest().subarray(0, 32));
    }
    return cat(...out);
  }
  async function decryptFile(b, kr, opts = {}) {
    if (b.length < 12 || fromUtf8(b.subarray(0, 4)) !== "TRPF") throw new TropfenError("Das ist keine Tropfen-Datei (.trpf): Kennung „TRPF“ fehlt.");
    const ver = b[4], stage = b[5], flags = b[6];
    if (ver !== 1) throw new TropfenError(`Tropfen-Datei Version ${ver} wird nicht unterstützt.`);
    if (stage !== 2 && stage !== 3 || flags & ~1) throw new TropfenError("Tropfen-Datei: Kopf beschädigt.");
    const dv = new DataView(b.buffer, b.byteOffset, b.byteLength);
    const chunk = dv.getUint32(8);
    if (chunk < 1024 || chunk > 64 << 20) throw new TropfenError("Tropfen-Datei: Blockgröße ungültig.");
    const hl = 12 + 24 + (stage === 3 ? 56 : 0);
    if (b.length < hl) throw new TropfenError("Tropfen-Datei: Kopf abgeschnitten.");
    const head = b.subarray(0, hl), n2 = b.subarray(12, 36), salt3 = stage === 3 ? b.subarray(36, 68) : null, n3 = stage === 3 ? b.subarray(68, 92) : null;
    const hh = sha512(cat(FCTX, utf8("/head|"), head)).subarray(0, 32);
    const K = fileKeys(stage, kr, n2, salt3, n3);
    const mac = stage === 3 ? new Hmac512(K.mac).update(cat(FCTX, utf8("/mac|"), head)) : null;
    const maxct = chunk + Math.floor(chunk / 100) + 1024 + 32;
    let pos = hl;
    const readRec = () => {
      if (pos + 4 > b.length) throw new TropfenError("Tropfen-Datei ist abgeschnitten (Ende fehlt).");
      const lb = b.subarray(pos, pos + 4), n = dv.getUint32(pos);
      pos += 4;
      if (n === 0) {
        if (mac) mac.update(lb);
        return null;
      }
      if (n > maxct) throw new TropfenError("Tropfen-Datei: Blocklänge ungültig (Datei beschädigt).");
      if (pos + n > b.length) throw new TropfenError("Tropfen-Datei ist abgeschnitten (Ende fehlt).");
      const c = b.subarray(pos, pos + n);
      pos += n;
      if (mac) mac.update(cat(lb, c));
      return c;
    };
    const openRec = async (i2, c, last) => {
      const p = await openBlock(K, n2, i2, last, c, hh);
      if (p) return p;
      if (i2 === 0) throw new TropfenError("Tropfen-Datei: Prüfung fehlgeschlagen – " + (stage === 2 ? "Master S2" : "Master S2, Master S3 oder Zusatzschlüssel") + " falsch, oder die Datei ist beschädigt.", "auth");
      throw new TropfenError(`Tropfen-Datei: Block ${i2} ist beschädigt oder verändert (Prüfsumme falsch).`);
    };
    let cur = readRec();
    if (!cur) throw new TropfenError("Tropfen-Datei: keine Metadaten (beschädigt).");
    let nxt = readRec();
    const metaRaw = await openRec(0, cur, nxt === null);
    let meta;
    try {
      meta = JSON.parse(fromUtf8(metaRaw));
      if (typeof meta.size !== "number") throw 0;
    } catch {
      throw new TropfenError("Tropfen-Datei: Metadaten unlesbar.");
    }
    let name = String(meta.name || "").split(/[\\/]/).pop().trim() || "entschluesselt.bin";
    name = Array.from(name, (c) => '<>:"/\\|?*\0'.includes(c) || c.charCodeAt(0) < 32 ? "_" : c).join("").slice(0, 200);
    if (name === "." || name === ".." || !name) name = "entschluesselt.bin";
    const parts = [];
    let i = 1, done = 0;
    cur = nxt;
    while (cur !== null) {
      nxt = readRec();
      let p = await openRec(i, cur, nxt === null);
      if (flags & 1) {
        try {
          p = await zlibDecompress(p, chunk);
        } catch (e) {
          throw e instanceof TropfenError ? e : new TropfenError(`Tropfen-Datei: Block ${i} lässt sich nicht entpacken.`);
        }
      }
      parts.push(p);
      done += p.length;
      i++;
      if (done > meta.size) throw new TropfenError("Tropfen-Datei: mehr Daten als angegeben (verändert).");
      opts.onProgress && opts.onProgress(meta.size ? done / meta.size : 1);
      cur = nxt;
    }
    if (mac) {
      mac.update(be64(i));
      const tag2 = b.subarray(pos, pos + 32);
      pos += 32;
      if (tag2.length !== 32 || !eq(mac.digest().subarray(0, 32), tag2)) throw new TropfenError("Tropfen-Datei: Gesamtprüfung (HMAC-SHA-512) fehlgeschlagen – Datei verändert.");
    }
    if (pos !== b.length) throw new TropfenError("Tropfen-Datei: Daten nach dem Ende (verändert oder zusammengeklebt).");
    if (done !== meta.size) throw new TropfenError("Tropfen-Datei: Größe stimmt nicht (abgeschnitten oder verändert).");
    return { name, size: meta.size, mtime: meta.mtime, typ: meta.typ || "", stage, data: cat(...parts) };
  }
  function tarBuild(files, dirs = []) {
    const parts = [], enc2 = (s) => utf8(s);
    const oct = (n, len) => utf8(n.toString(8).padStart(len - 1, "0") + "\0");
    function header(name, size, mtime, type) {
      const h2 = new Uint8Array(512), put = (b, off) => h2.set(b.subarray(0, Math.min(b.length, 512 - off)), off);
      const nb = enc2(name), ascii = /^[\x20-\x7e]*$/.test(name);
      let pax = null;
      if (nb.length > 100 || !ascii || size > 8589934591) {
        const rec = (k) => {
          const body = ` ${k}
`;
          let len = enc2(body).length;
          let L = len + String(len).length;
          if (String(L).length !== String(L - String(len).length).length) L++;
          return `${L}${body}`;
        };
        pax = enc2(rec(`path=${name}`) + (size > 8589934591 ? rec(`size=${size}`) : ""));
      }
      put(enc2(ascii && nb.length <= 100 ? name : name.replace(/[^\x20-\x7e]/g, "_").slice(-99)), 0);
      put(oct(type === "5" ? 493 : 420, 8), 100);
      put(oct(0, 8), 108);
      put(oct(0, 8), 116);
      put(oct(size > 8589934591 ? 0 : size, 12), 124);
      put(oct(Math.max(0, Math.floor(mtime)), 12), 136);
      h2.fill(32, 148, 156);
      h2[156] = type.charCodeAt(0);
      put(enc2("ustar\0"), 257);
      put(enc2("00"), 263);
      let sum = 0;
      for (const x of h2) sum += x;
      put(utf8(sum.toString(8).padStart(6, "0") + "\0 "), 148);
      return { h: h2, pax };
    }
    const add = (name, data, mtime, type) => {
      const { h: h2, pax } = header(name, data.length, mtime, type);
      if (pax) {
        const ph = header("././@PaxHeader", pax.length, mtime, "x").h;
        parts.push(ph, pax, new Uint8Array((512 - pax.length % 512) % 512));
      }
      parts.push(h2, data, new Uint8Array((512 - data.length % 512) % 512));
    };
    for (const d of dirs) add(d.path.replace(/\/?$/, "/"), new Uint8Array(0), d.mtime || Date.now() / 1e3, "5");
    for (const f of files) add(f.path, f.data, f.mtime || Date.now() / 1e3, "0");
    parts.push(new Uint8Array(1024));
    return cat(...parts);
  }

  // src/funk/ldpc.js
  var ShakeU32 = class {
    constructor(seed) {
      this.seed = seed;
      this.ctr = 0;
      this.buf = new Uint8Array(0);
      this.pos = 0;
    }
    u32() {
      if (this.pos + 4 > this.buf.length) {
        const c = new Uint8Array(8);
        new DataView(c.buffer).setBigUint64(0, BigInt(this.ctr));
        this.buf = shake256(cat(this.seed, c), 4096);
        this.ctr++;
        this.pos = 0;
      }
      const b = this.buf, p = this.pos;
      this.pos += 4;
      return (b[p] << 24 | b[p + 1] << 16 | b[p + 2] << 8 | b[p + 3]) >>> 0;
    }
  };
  var gcd = (a, b) => {
    while (b) {
      const t = a % b;
      a = b;
      b = t;
    }
    return a;
  };
  var IRALDPC = class {
    constructor(n, k, wcol = 4) {
      this.n = n;
      this.k = k;
      const m = this.m = n - k;
      const rnd = new ShakeU32(utf8(`Tropfen/LDPC/IRA/v1|${n}|${k}|${wcol}|`));
      const deg = new Float64Array(m), used = /* @__PURE__ */ new Set();
      for (let i = 0; i < m - 1; i++) used.add(i * m + i + 1);
      const ev = [], ec = [], key3 = new Float64Array(m), rej = new Uint8Array(m);
      for (let c = 0; c < k; c++) {
        const chosen = [];
        for (let w = 0; w < wcol; w++) {
          let a = rnd.u32() % m;
          while (gcd(a, m) !== 1 || a === 0) a = (a + 1) % m;
          const b = rnd.u32() % m;
          for (let r = 0; r < m; r++) key3[r] = deg[r] * m + (r * a + b) % m;
          rej.fill(0);
          let pick2 = -1;
          for (; ; ) {
            let best = -1, bk = Infinity;
            for (let r2 = 0; r2 < m; r2++) if (!rej[r2] && key3[r2] < bk) {
              bk = key3[r2];
              best = r2;
            }
            if (best < 0) throw new Error("LDPC-Konstruktion: keine Zeile frei");
            const r = best;
            if (!chosen.includes(r) && !chosen.some((q) => used.has(Math.min(r, q) * m + Math.max(r, q)))) {
              pick2 = r;
              break;
            }
            rej[r] = 1;
          }
          chosen.push(pick2);
        }
        for (let i = 0; i < chosen.length; i++) for (let j = i + 1; j < chosen.length; j++)
          used.add(Math.min(chosen[i], chosen[j]) * m + Math.max(chosen[i], chosen[j]));
        for (const r of chosen) {
          deg[r]++;
          ev.push(c);
          ec.push(r);
        }
      }
      for (let j = 0; j < m; j++) {
        ev.push(k + j);
        ec.push(j);
        if (j + 1 < m) {
          ev.push(k + j);
          ec.push(j + 1);
        }
      }
      const order = ev.map((_, i) => i).sort((x, y) => ec[x] - ec[y] || ev[x] - ev[y]);
      const E = order.length;
      this.eVar = Int32Array.from(order, (i) => ev[i]);
      this.eChk = Int32Array.from(order, (i) => ec[i]);
      this.cStart = new Int32Array(m + 1);
      for (let e = 0; e < E; e++) this.cStart[this.eChk[e] + 1]++;
      for (let r = 0; r < m; r++) this.cStart[r + 1] += this.cStart[r];
      this.vStart = new Int32Array(n + 1);
      for (let e = 0; e < E; e++) this.vStart[this.eVar[e] + 1]++;
      for (let v = 0; v < n; v++) this.vStart[v + 1] += this.vStart[v];
      this.vEdges = new Int32Array(E);
      const fill2 = this.vStart.slice(0, n);
      for (let e = 0; e < E; e++) this.vEdges[fill2[this.eVar[e]]++] = e;
    }
    /** info: Uint8Array(k) Bits -> Uint8Array(n) */
    encode(info) {
      const { n, k, m } = this, out = new Uint8Array(n);
      out.set(info.subarray(0, k));
      const t = new Uint8Array(m);
      for (let r = 0; r < m; r++) {
        let x = 0;
        for (let e = this.cStart[r]; e < this.cStart[r + 1]; e++) {
          const v = this.eVar[e];
          if (v < k) x ^= info[v];
        }
        t[r] = x;
      }
      let p = 0;
      for (let r = 0; r < m; r++) {
        p ^= t[r];
        out[k + r] = p;
      }
      return out;
    }
    /** llr (positiv = Bit 0) -> {hard, ok, post} */
    decode(llr, iters = 60) {
      const { n, m } = this, E = this.eVar.length;
      const L = Float64Array.from(llr), post = Float64Array.from(llr);
      const c2v = new Float64Array(E), v2c = new Float64Array(E), phi = new Float64Array(E);
      const synOk = () => {
        for (let r = 0; r < m; r++) {
          let x = 0;
          for (let e = this.cStart[r]; e < this.cStart[r + 1]; e++) if (post[this.eVar[e]] < 0) x ^= 1;
          if (x) return false;
        }
        return true;
      };
      let ok = false;
      for (let it = 0; it <= iters; it++) {
        if (synOk()) {
          ok = true;
          break;
        }
        if (it === iters) break;
        for (let r = 0; r < m; r++) {
          const a0 = this.cStart[r], a1 = this.cStart[r + 1];
          let sum = 0, par = 0;
          for (let e = a0; e < a1; e++) {
            const v = post[this.eVar[e]] - c2v[e];
            v2c[e] = v;
            let a = Math.abs(v);
            a = a < 1e-7 ? 1e-7 : a > 30 ? 30 : a;
            const p = -Math.log(Math.tanh(a * 0.5));
            phi[e] = p;
            sum += p;
            if (v < 0) par ^= 1;
          }
          for (let e = a0; e < a1; e++) {
            let s = sum - phi[e];
            s = s < 1e-7 ? 1e-7 : s > 30 ? 30 : s;
            const mag = -Math.log(Math.tanh(s * 0.5));
            c2v[e] = par ^ (v2c[e] < 0 ? 1 : 0) ? -mag : mag;
          }
        }
        for (let v = 0; v < n; v++) {
          let s = L[v];
          for (let j = this.vStart[v]; j < this.vStart[v + 1]; j++) s += c2v[this.vEdges[j]];
          post[v] = s;
        }
      }
      const hard = new Uint8Array(n);
      for (let v = 0; v < n; v++) hard[v] = post[v] < 0 ? 1 : 0;
      return { hard, ok, post };
    }
  };
  var CODES = /* @__PURE__ */ new Map();
  function ldpcCode(n, k, wcol = 4) {
    const key3 = `${n}|${k}|${wcol}`;
    if (!CODES.has(key3)) CODES.set(key3, new IRALDPC(n, k, wcol));
    return CODES.get(key3);
  }

  // src/funk/fft.js
  var TW = /* @__PURE__ */ new Map();
  function twiddles(n) {
    let t = TW.get(n);
    if (!t) {
      t = { c: new Float64Array(n / 2), s: new Float64Array(n / 2), rev: new Uint32Array(n) };
      for (let i = 0; i < n / 2; i++) {
        t.c[i] = Math.cos(2 * Math.PI * i / n);
        t.s[i] = Math.sin(2 * Math.PI * i / n);
      }
      const bits = Math.log2(n) | 0;
      for (let i = 0; i < n; i++) {
        let r = 0, x = i;
        for (let b = 0; b < bits; b++) {
          r = r << 1 | x & 1;
          x >>= 1;
        }
        t.rev[i] = r;
      }
      if (TW.size > 24) TW.delete(TW.keys().next().value);
      TW.set(n, t);
    }
    return t;
  }
  function fft2(re, im, inverse = false) {
    const n = re.length;
    if (n <= 1) return;
    const { c, s, rev } = twiddles(n);
    for (let i = 0; i < n; i++) {
      const j = rev[i];
      if (j > i) {
        let t = re[i];
        re[i] = re[j];
        re[j] = t;
        t = im[i];
        im[i] = im[j];
        im[j] = t;
      }
    }
    const sg = inverse ? 1 : -1;
    for (let size = 2; size <= n; size <<= 1) {
      const half = size >> 1, step = n / size;
      for (let st = 0; st < n; st += size) {
        for (let k = 0, ti = 0; k < half; k++, ti += step) {
          const wr = c[ti], wi = sg * s[ti];
          const a = st + k, b = a + half;
          const xr = re[b] * wr - im[b] * wi, xi = re[b] * wi + im[b] * wr;
          re[b] = re[a] - xr;
          im[b] = im[a] - xi;
          re[a] += xr;
          im[a] += xi;
        }
      }
    }
  }
  var pow2 = (n) => {
    let m = 1;
    while (m < n) m <<= 1;
    return m;
  };
  function factors(n) {
    const f = [];
    for (const p of [4, 2, 3, 5, 7]) while (n % p === 0) {
      f.push(p);
      n /= p;
    }
    return n === 1 ? f : null;
  }
  function nextSmooth(n) {
    for (let m = Math.max(1, n); ; m++) if (factors(m)) return m;
  }
  function mixed(re, im, inverse) {
    const n = re.length, fs = factors(n), sg = inverse ? 1 : -1;
    const C = new Float64Array(n), S = new Float64Array(n);
    for (let i = 0; i < n; i++) {
      const a = 2 * Math.PI * i / n;
      C[i] = Math.cos(a);
      S[i] = sg * Math.sin(a);
    }
    const oR = new Float64Array(n), oI = new Float64Array(n), tR = new Float64Array(n), tI = new Float64Array(n);
    const zr = new Float64Array(8), zi = new Float64Array(8);
    function rec(off, st, len, fi, outR, outI, o, tmpR, tmpI) {
      if (len === 1) {
        outR[o] = re[off];
        outI[o] = im[off];
        return;
      }
      const p = fs[fi], m = len / p, scale = n / len, wp = n / p;
      for (let r = 0; r < p; r++) rec(off + r * st, st * p, m, fi + 1, tmpR, tmpI, o + r * m, outR, outI);
      for (let k = 0; k < m; k++) {
        for (let r = 0; r < p; r++) {
          const yr = tmpR[o + r * m + k], yi = tmpI[o + r * m + k];
          if (r === 0 || k === 0) {
            zr[r] = yr;
            zi[r] = yi;
            continue;
          }
          const idx = r * k * scale, wr = C[idx], wi = S[idx];
          zr[r] = yr * wr - yi * wi;
          zi[r] = yr * wi + yi * wr;
        }
        if (p === 2) {
          outR[o + k] = zr[0] + zr[1];
          outI[o + k] = zi[0] + zi[1];
          outR[o + k + m] = zr[0] - zr[1];
          outI[o + k + m] = zi[0] - zi[1];
        } else if (p === 4) {
          const ar = zr[0] + zr[2], ai = zi[0] + zi[2], br = zr[0] - zr[2], bi = zi[0] - zi[2];
          const cr = zr[1] + zr[3], ci = zi[1] + zi[3], dr = zr[1] - zr[3], di = zi[1] - zi[3];
          const er = sg < 0 ? di : -di, ei = sg < 0 ? -dr : dr;
          outR[o + k] = ar + cr;
          outI[o + k] = ai + ci;
          outR[o + k + m] = br + er;
          outI[o + k + m] = bi + ei;
          outR[o + k + 2 * m] = ar - cr;
          outI[o + k + 2 * m] = ai - ci;
          outR[o + k + 3 * m] = br - er;
          outI[o + k + 3 * m] = bi - ei;
        } else {
          for (let q = 0; q < p; q++) {
            let sr = 0, si = 0;
            for (let r = 0; r < p; r++) {
              const idx = r * q % p * wp, wr = C[idx], wi = S[idx];
              sr += zr[r] * wr - zi[r] * wi;
              si += zr[r] * wi + zi[r] * wr;
            }
            outR[o + k + q * m] = sr;
            outI[o + k + q * m] = si;
          }
        }
      }
    }
    rec(0, 1, n, 0, oR, oI, 0, tR, tI);
    return [oR, oI];
  }
  function fft(reIn, imIn, inverse = false) {
    const n = reIn.length;
    const re = Float64Array.from(reIn), im = imIn ? Float64Array.from(imIn) : new Float64Array(n);
    if ((n & n - 1) === 0) {
      fft2(re, im, inverse);
      return [re, im];
    }
    if (factors(n)) return mixed(re, im, inverse);
    const m = pow2(2 * n - 1), sg = inverse ? 1 : -1;
    const wr = new Float64Array(n), wi = new Float64Array(n);
    for (let k = 0; k < n; k++) {
      const a = Math.PI * (k * k % (2 * n)) / n;
      wr[k] = Math.cos(a);
      wi[k] = sg * Math.sin(a);
    }
    const ar = new Float64Array(m), ai = new Float64Array(m), br = new Float64Array(m), bi = new Float64Array(m);
    for (let k = 0; k < n; k++) {
      ar[k] = re[k] * wr[k] - im[k] * wi[k];
      ai[k] = re[k] * wi[k] + im[k] * wr[k];
    }
    br[0] = wr[0];
    bi[0] = -wi[0];
    for (let k = 1; k < n; k++) {
      br[k] = br[m - k] = wr[k];
      bi[k] = bi[m - k] = -wi[k];
    }
    fft2(ar, ai);
    fft2(br, bi);
    for (let k = 0; k < m; k++) {
      const r = ar[k] * br[k] - ai[k] * bi[k], i = ar[k] * bi[k] + ai[k] * br[k];
      ar[k] = r;
      ai[k] = i;
    }
    fft2(ar, ai, true);
    for (let k = 0; k < n; k++) {
      const r = ar[k] / m, i = ai[k] / m;
      re[k] = r * wr[k] - i * wi[k];
      im[k] = r * wi[k] + i * wr[k];
    }
    return [re, im];
  }
  function rfft(x, n = x.length) {
    const re = new Float64Array(n);
    re.set(x.length > n ? x.subarray(0, n) : x);
    const [R, I] = fft(re, null, false);
    const h2 = (n >> 1) + 1;
    return [R.slice(0, h2), I.slice(0, h2)];
  }
  function irfft(Xr, Xi, n) {
    const re = new Float64Array(n), im = new Float64Array(n);
    const h2 = (n >> 1) + 1, L = Math.min(h2, Xr.length);
    for (let k = 0; k < L; k++) {
      re[k] = Xr[k];
      im[k] = Xi[k];
    }
    im[0] = 0;
    if (n % 2 === 0 && L === h2) im[h2 - 1] = 0;
    for (let k = 1; k < h2; k++) {
      if (n - k > k || n % 2 === 1) {
        if (n - k !== k) {
          re[n - k] = re[k];
          im[n - k] = -im[k];
        }
      }
    }
    const [R] = fft(re, im, true);
    for (let i = 0; i < n; i++) R[i] /= n;
    return R;
  }

  // src/funk/ofdm.js
  var LAST_CONST = { seq: 0, b: 0, pts: null };
  var PILOT_SPACING = 12;
  var PILOT_SHIFT = 3;
  var PILOT_PERIOD = 4;
  var PILOT_BOOST = 4 / 3;
  var OFDM_PROFILE_DEFS = {
    0: ["Funk 3 kHz", "Walkie-Talkie / FM / AM über Mikrofon und Lautsprecher", 8e3, 256, 32, 13, 92],
    1: ["Funk schmal", "schmale oder alte Funkgeräte, starke Rand-Dämpfung", 8e3, 256, 32, 19, 83],
    2: ["Breit 5 kHz", "Datenbuchse/9600-Port, Kabel, PC – Funk nur mit ≥ 5 kHz NF-Bandbreite", 12e3, 384, 48, 13, 152]
  };
  var PIDS = [0, 1, 2];
  var OFDM_MODS = [1, 2, 4, 6, 8, 10];
  var OFDM_MOD_NAMES = { 1: "BPSK", 2: "QPSK", 4: "16-QAM", 6: "64-QAM", 8: "256-QAM", 10: "1024-QAM" };
  var OFDM_RATES = [[1, 2], [2, 3], [3, 4], [5, 6], [1, 3]];
  var OFDM_RATE_NAMES = ["1/2", "2/3", "3/4", "5/6", "1/3"];
  var LDPC_N = 2304;
  var HDR_N = 256;
  var HDR_K = 64;
  var OFDM_VERSION = 1;
  var PTYPE_RAW = 1;
  var PTYPE_TEXT = 2;
  var PTYPE_TEST = 4;
  var PTYPE_FOUNTAIN = 5;
  var PTYPE_CTRL = 6;
  var PTYPE_LINK = 7;
  var CLIP_TABLE = { 1: [1.5, 1.5, 1.5, 1.5, 1.5], 2: [1.6, 1.6, 1.6, 1.6, 1.6], 4: [1.7, 1.8, 1.9, 2.1, 1.7], 6: [2.1, 2.3, 2.4, 2.5, 2.1], 8: [2.4, 2.6, 2.8, 3, 2.4], 10: [2.6, 3, 3.2, 3.4, 2.6] };
  var CLIP_CLEAN = { 1: 2.2, 2: 2.4, 4: 2.8, 6: 3.2, 8: 3.6, 10: 3.6 };
  var clipRatio = (b, ri, spitze = "leistung") => spitze === "sauber" ? CLIP_CLEAN[b] : CLIP_TABLE[b][ri];
  var OFDM_PEAK = 0.89;
  var OFDM_MAX_PAYLOAD = 512 << 10;
  var OFDMError = class extends Error {
  };
  var OFDMNotFound = class extends OFDMError {
  };
  var pmod = (a, m) => (a % m + m) % m;
  function nPilots(Nc, s) {
    const first = pmod(PILOT_SHIFT * (s % PILOT_PERIOD), PILOT_SPACING);
    return first >= Nc ? 0 : Math.floor((Nc - 1 - first) / PILOT_SPACING) + 1;
  }
  function geom(pid) {
    const [, , fs, N, cp, klo, khi] = OFDM_PROFILE_DEFS[pid];
    return { fs, N, cp, klo, khi, Nc: khi - klo + 1 };
  }
  function ofdmNetBps(pid, b, ri) {
    const { fs, N, cp, Nc } = geom(pid), [n, d] = OFDM_RATES[ri];
    let avg = 0;
    for (let s = 0; s < PILOT_PERIOD; s++) avg += Nc - nPilots(Nc, s);
    return avg / PILOT_PERIOD * b * n / d * fs / (N + cp);
  }
  function frameDims(pid, b, ri, length) {
    const { Nc } = geom(pid), [n, d] = OFDM_RATES[ri], k = Math.floor(LDPC_N * n / d);
    const Lb = 8 * (length + 4), ncw = Math.max(1, Math.ceil(Lb / k));
    let H = 0, cap = 0;
    while (cap < HDR_N) {
      cap += Nc - nPilots(Nc, H);
      H++;
    }
    const nq = Math.ceil(ncw * LDPC_N / b);
    let D = 0;
    cap = 0;
    while (cap < nq) {
      cap += Nc - nPilots(Nc, H + D);
      D++;
    }
    return { k, Lb, ncw, H, nq, D, S: H + D };
  }
  function ofdmFrameSeconds(pid, b, ri, length) {
    const { fs, N, cp } = geom(pid), S = frameDims(pid, b, ri, length).S;
    return (2 * cp + 2 * N + S * (N + cp) + cp + N) / fs;
  }
  var Profile = class {
    constructor(pid) {
      const [name, desc, fs, N, cp, klo, khi] = OFDM_PROFILE_DEFS[pid];
      Object.assign(this, { pid, name, desc, fs, N, cp, klo, khi });
      const Nc = this.Nc = khi - klo + 1;
      this.Ns = N + cp;
      this.df = fs / N;
      this.fLo = klo * this.df;
      this.fHi = khi * this.df;
      this.backoff = Math.floor(cp / 4);
      this.k = Float64Array.from({ length: Nc }, (_, c) => klo + c);
      const seed = utf8(`Tropfen/OFDM/v1/profile${pid}`);
      const q = shake256(cat(seed, utf8("/lts")), Nc), pv = shake256(cat(seed, utf8("/pilot")), Nc);
      this.ltsR = new Float64Array(Nc);
      this.ltsI = new Float64Array(Nc);
      this.pilotVal = new Float64Array(Nc);
      for (let c = 0; c < Nc; c++) {
        const a = Math.PI / 4 + Math.PI / 2 * (q[c] & 3);
        this.ltsR[c] = Math.cos(a);
        this.ltsI[c] = Math.sin(a);
        this.pilotVal[c] = (1 - 2 * (pv[c] & 1)) * PILOT_BOOST;
      }
      this.cosT = new Float64Array(Nc * N);
      this.sinT = new Float64Array(Nc * N);
      for (let c = 0; c < Nc; c++) for (let n = 0; n < N; n++) {
        const a = 2 * Math.PI * (this.k[c] * n % N) / N;
        this.cosT[c * N + n] = Math.cos(a);
        this.sinT[c * N + n] = Math.sin(a);
      }
      this.ltsTime = this.ifft(this.ltsR, this.ltsI);
      this.symRate = fs / this.Ns;
      this.pmasks = [0, 1, 2, 3].map((s) => Uint8Array.from({ length: Nc }, (_, c) => pmod(c - PILOT_SHIFT * (s % PILOT_PERIOD), PILOT_SPACING) === 0 ? 1 : 0));
    }
    pilotMask(s) {
      return this.pmasks[s % PILOT_PERIOD];
    }
    /** Träger (Nc) -> Zeit (N) */
    ifft(Xr, Xi) {
      const { N, Nc } = this, out = new Float64Array(N), sc = 2 / Math.sqrt(2 * Nc);
      for (let c = 0; c < Nc; c++) {
        const xr = Xr[c], xi = Xi[c];
        if (!xr && !xi) continue;
        const o = c * N;
        for (let n = 0; n < N; n++) out[n] += xr * this.cosT[o + n] - xi * this.sinT[o + n];
      }
      for (let n = 0; n < N; n++) out[n] *= sc;
      return out;
    }
    /** Zeit (N Werte ab off, außerhalb = 0) -> Träger; optional Phasendrehung um fr Samples */
    fft(y, off, fr = 0) {
      const { N, Nc } = this, re = new Float64Array(Nc), im = new Float64Array(Nc), sc = Math.sqrt(2 * Nc) / N;
      const seg = new Float64Array(N);
      for (let n = 0; n < N; n++) {
        const i = off + n;
        seg[n] = i >= 0 && i < y.length ? y[i] : 0;
      }
      for (let c = 0; c < Nc; c++) {
        let r = 0, q = 0;
        const o = c * N;
        for (let n = 0; n < N; n++) {
          r += seg[n] * this.cosT[o + n];
          q -= seg[n] * this.sinT[o + n];
        }
        r *= sc;
        q *= sc;
        if (fr) {
          const a = 2 * Math.PI * this.k[c] * fr / N, cr = Math.cos(a), ci = Math.sin(a);
          re[c] = r * cr - q * ci;
          im[c] = r * ci + q * cr;
        } else {
          re[c] = r;
          im[c] = q;
        }
      }
      return [re, im];
    }
  };
  var PROFILES = /* @__PURE__ */ new Map();
  function ofdmProfile(pid) {
    if (!PROFILES.has(pid)) PROFILES.set(pid, new Profile(pid));
    return PROFILES.get(pid);
  }
  function resampleFft(x, fsIn, fsOut) {
    if (fsIn === fsOut) return Float64Array.from(x);
    const g = gcd2(fsIn, fsOut), up = fsOut / g, down = fsIn / g;
    const L = x.length, Lp = nextSmooth(Math.ceil(L / down)) * down;
    const [Xr, Xi] = rfft(x, Lp);
    const Lo = Lp / down * up, ho = Math.floor(Lo / 2) + 1;
    const Or = new Float64Array(ho), Oi = new Float64Array(ho);
    const m = Math.min(Xr.length, ho) - (up < down ? 1 : 0);
    for (let i = 0; i < m; i++) {
      Or[i] = Xr[i];
      Oi[i] = Xi[i];
    }
    const y = irfft(Or, Oi, Lo), f = Lo / Lp;
    const n = Math.round(L * up / down), out = new Float64Array(n);
    for (let i = 0; i < n; i++) out[i] = y[i] * f;
    return out;
  }
  function gcd2(a, b) {
    while (b) {
      const t = a % b;
      a = b;
      b = t;
    }
    return a;
  }
  function bandFilter(x, fs, fLo, fHi, trans = 100) {
    const L = x.length;
    if (!L) return new Float64Array(0);
    const Lf = nextSmooth(L);
    const [Xr, Xi] = rfft(x, Lf);
    for (let i = 0; i < Xr.length; i++) {
      const f = i * fs / Lf;
      let g = 1;
      if (f < fLo) g = 0.5 * (1 + Math.cos(Math.PI * Math.min(1, Math.max(0, (fLo - f) / trans))));
      else if (f > fHi) g = 0.5 * (1 + Math.cos(Math.PI * Math.min(1, Math.max(0, (f - fHi) / trans))));
      Xr[i] *= g;
      Xi[i] *= g;
    }
    return irfft(Xr, Xi, Lf).slice(0, L);
  }
  function bitsOf(bytes, n) {
    const o = new Uint8Array(n);
    for (let i = 0; i < n; i++) o[i] = bytes[i >> 3] >> 7 - (i & 7) & 1;
    return o;
  }
  function prbsBits(tag2, n) {
    return bitsOf(shake256(cat(utf8("Tropfen/OFDM/prbs|"), tag2), n + 7 >> 3), n);
  }
  var HDR_SCR = null;
  var hdrScrambler = () => HDR_SCR || (HDR_SCR = prbsBits(utf8("hdr-scr"), HDR_N));
  var IL = /* @__PURE__ */ new Map();
  function interleaver(tag2, n) {
    const key3 = String.fromCharCode(...tag2) + "|" + n;
    if (IL.has(key3)) return IL.get(key3);
    const k = shake256(cat(utf8("Tropfen/OFDM/il|"), tag2), 8 * n), dv = new DataView(k.buffer, k.byteOffset, k.byteLength);
    const hi = new Uint32Array(n), lo = new Uint32Array(n);
    for (let i = 0; i < n; i++) {
      hi[i] = dv.getUint32(8 * i);
      lo[i] = dv.getUint32(8 * i + 4);
    }
    const idx = Array.from({ length: n }, (_, i) => i).sort((a, b) => hi[a] - hi[b] || lo[a] - lo[b] || a - b);
    const p = Int32Array.from(idx);
    if (IL.size > 16) IL.delete(IL.keys().next().value);
    IL.set(key3, p);
    return p;
  }
  var tagOf = (pid, b, ri, ncw) => utf8(`${pid}|${b}|${ri}|${ncw}`);
  var AX = /* @__PURE__ */ new Map();
  function qamAxis(b) {
    if (AX.has(b)) return AX.get(b);
    let r;
    if (b === 1) r = { lv: [1, -1], pat: [[0], [1]], h: 1 };
    else {
      const h2 = b / 2, L = 1 << h2, sc = Math.sqrt(2 * (L * L - 1) / 3), lv = [], pat = [], lut = new Int32Array(L);
      for (let i = 0; i < L; i++) {
        lv.push((2 * i - (L - 1)) / sc);
        const g = i ^ i >> 1;
        pat.push(Array.from({ length: h2 }, (_, j) => g >> h2 - 1 - j & 1));
        lut[g] = i;
      }
      r = { lv, pat, h: h2, lut };
    }
    AX.set(b, r);
    return r;
  }
  function qamMap(bits, b) {
    const { lv, h: h2, lut } = qamAxis(b), M = bits.length / b, re = new Float64Array(M), im = new Float64Array(M);
    for (let i = 0; i < M; i++) {
      if (b === 1) {
        re[i] = bits[i] ? -1 : 1;
        continue;
      }
      let v = 0;
      for (let j = 0; j < h2; j++) v = v << 1 | bits[i * b + j];
      let w = 0;
      for (let j = 0; j < h2; j++) w = w << 1 | bits[i * b + h2 + j];
      re[i] = lv[lut[v]];
      im[i] = lv[lut[w]];
    }
    return [re, im];
  }
  function qamLlr(yr, yi, vr, b, M = yr.length) {
    const { lv, pat, h: h2 } = qamAxis(b), out = new Float64Array(M * b), d = new Float64Array(lv.length);
    const axis = (v, base, iv) => {
      for (let l = 0; l < lv.length; l++) {
        const t = v - lv[l];
        d[l] = t * t;
      }
      for (let j = 0; j < h2; j++) {
        let m1 = Infinity, m0 = Infinity;
        for (let l = 0; l < lv.length; l++) {
          if (pat[l][j]) {
            if (d[l] < m1) m1 = d[l];
          } else if (d[l] < m0) m0 = d[l];
        }
        out[base + j] = (m1 - m0) * iv;
      }
    };
    for (let i = 0; i < M; i++) {
      const iv = 1 / Math.max(vr[i], 1e-12);
      axis(yr[i], i * b, iv);
      if (b > 1) axis(yi[i], i * b + h2, iv);
    }
    return out;
  }
  function crcHqx(bytes, crc = 65535) {
    for (const by of bytes) {
      crc ^= by << 8;
      for (let i = 0; i < 8; i++) crc = crc & 32768 ? (crc << 1 ^ 4129) & 65535 : crc << 1 & 65535;
    }
    return crc;
  }
  var CRC32T = (() => {
    const t = new Uint32Array(256);
    for (let n = 0; n < 256; n++) {
      let c = n;
      for (let k = 0; k < 8; k++) c = c & 1 ? 3988292384 ^ c >>> 1 : c >>> 1;
      t[n] = c >>> 0;
    }
    return t;
  })();
  function crc32(b) {
    let x = 4294967295;
    for (const v of b) x = CRC32T[(x ^ v) & 255] ^ x >>> 8;
    return (x ^ 4294967295) >>> 0;
  }
  function hdrPack(pid, mi, ri, ptype, length, tidx = 0) {
    const ver = ri < 4 ? 1n : 2n, rf = ri < 4 ? ri : ri - 4;
    const v = ver << 44n | BigInt(pid) << 41n | BigInt(mi) << 38n | BigInt(rf) << 36n | BigInt(ptype) << 33n | BigInt(length) << 9n | BigInt(tidx & 511);
    const b = new Uint8Array(8);
    for (let i = 0; i < 6; i++) b[i] = Number(v >> BigInt(8 * (5 - i)) & 0xFFn);
    const c = crcHqx(b.subarray(0, 6));
    b[6] = c >> 8;
    b[7] = c & 255;
    return bitsOf(b, 64);
  }
  function hdrUnpack(bits) {
    const by = new Uint8Array(8);
    for (let i = 0; i < 64; i++) by[i >> 3] |= bits[i] << 7 - (i & 7);
    if (crcHqx(by.subarray(0, 6)) !== (by[6] << 8 | by[7])) return null;
    let v = 0n;
    for (let i = 0; i < 6; i++) v = v << 8n | BigInt(by[i]);
    const ver = Number(v >> 44n), pid = Number(v >> 41n & 7n), mi = Number(v >> 38n & 7n);
    let ri = Number(v >> 36n & 3n);
    const ptype = Number(v >> 33n & 7n), length = Number(v >> 9n & 0xFFFFFFn), tidx = Number(v & 0x1FFn);
    if (ver !== OFDM_VERSION && ver !== OFDM_VERSION + 1 || !(pid in OFDM_PROFILE_DEFS) || mi >= OFDM_MODS.length || ptype < 1 || ptype > 7) return null;
    if (ver === OFDM_VERSION + 1) {
      if (ri !== 0) return null;
      ri = 4;
    }
    return { pid, mi, b: OFDM_MODS[mi], ri, ptype, length, tidx };
  }
  function frameSymbols(P2, payload, ptype, b, ri, tidx = 0) {
    const dims = frameDims(P2.pid, b, ri, payload.length), tag2 = tagOf(P2.pid, b, ri, dims.ncw);
    let hbits = ldpcCode(HDR_N, HDR_K, 5).encode(hdrPack(P2.pid, OFDM_MODS.indexOf(b), ri, ptype, payload.length, tidx));
    const hs = hdrScrambler();
    hbits = hbits.map((x, i) => x ^ hs[i]);
    const crc = crc32(payload), pl = cat(payload, Uint8Array.of(crc >>> 24, crc >>> 16 & 255, crc >>> 8 & 255, crc & 255));
    const pb = bitsOf(pl, pl.length * 8);
    const code = ldpcCode(LDPC_N, dims.k), nbits = dims.ncw * LDPC_N, cw = new Uint8Array(nbits);
    for (let w = 0; w < dims.ncw; w++) {
      const info = new Uint8Array(dims.k);
      info.set(pb.subarray(w * dims.k, Math.min(pb.length, (w + 1) * dims.k)));
      cw.set(code.encode(info), w * LDPC_N);
    }
    const perm = interleaver(tag2, nbits), scr = prbsBits(cat(tag2, utf8("/scr")), nbits);
    const all = new Uint8Array(dims.nq * b);
    for (let i = 0; i < nbits; i++) all[i] = cw[perm[i]] ^ scr[i];
    all.set(prbsBits(cat(tag2, utf8("/pad")), dims.nq * b - nbits), nbits);
    const [qr, qi] = qamMap(all, b);
    const { S, H } = dims, Nc = P2.Nc;
    const Xr = Array.from({ length: S }, () => new Float64Array(Nc)), Xi = Array.from({ length: S }, () => new Float64Array(Nc));
    let hpos = 0, qpos = 0;
    for (let s = 0; s < S; s++) {
      const pm = P2.pilotMask(s), dc = [];
      for (let c = 0; c < Nc; c++) {
        if (pm[c]) Xr[s][c] = P2.pilotVal[c];
        else dc.push(c);
      }
      if (s < H) {
        const take = Math.min(dc.length, HDR_N - hpos), fill2 = prbsBits(cat(tag2, utf8("/hfill"), Uint8Array.of(s)), dc.length - take);
        for (let j = 0; j < dc.length; j++) Xr[s][dc[j]] = 1 - 2 * (j < take ? hbits[hpos + j] : fill2[j - take]);
        hpos += take;
      } else {
        const take = Math.min(dc.length, dims.nq - qpos);
        let tr = null, ti = null;
        if (take < dc.length) [tr, ti] = qamMap(prbsBits(cat(tag2, utf8("/tail")), (dc.length - take) * b), b);
        for (let j = 0; j < dc.length; j++) {
          if (j < take) {
            Xr[s][dc[j]] = qr[qpos + j];
            Xi[s][dc[j]] = qi[qpos + j];
          } else {
            Xr[s][dc[j]] = tr[j - take];
            Xi[s][dc[j]] = ti[j - take];
          }
        }
        qpos += take;
      }
    }
    return { Xr, Xi, dims, tag: tag2 };
  }
  function frameBody(P2, Xr, Xi, clip) {
    const { N, cp } = P2, lts = P2.ltsTime, S = Xr.length;
    let body = new Float64Array(2 * cp + 2 * N + S * (N + cp) + cp + N), p = 0;
    body.set(lts.subarray(N - 2 * cp), p);
    p += 2 * cp;
    body.set(lts, p);
    p += N;
    body.set(lts, p);
    p += N;
    for (let s = 0; s < S; s++) {
      const t = P2.ifft(Xr[s], Xi[s]);
      body.set(t.subarray(N - cp), p);
      p += cp;
      body.set(t, p);
      p += N;
    }
    body.set(lts.subarray(N - cp), p);
    p += cp;
    body.set(lts, p);
    let e = 0;
    for (const v of body) e += v * v;
    const A = clip * Math.sqrt(e / body.length);
    for (let it = 0; it < 3; it++) {
      for (let i = 0; i < body.length; i++) body[i] = body[i] > A ? A : body[i] < -A ? -A : body[i];
      body = bandFilter(body, P2.fs, P2.fLo - 60, P2.fHi + 60);
    }
    return body;
  }
  function leadTone(fs, freq, rms2, seconds) {
    const n = Math.round(seconds * fs), out = new Float64Array(n), nr = Math.min(n, Math.floor(0.02 * fs));
    for (let i = 0; i < n; i++) out[i] = Math.SQRT2 * rms2 * Math.sin(2 * Math.PI * freq * i / fs);
    for (let i = 0; i < nr; i++) out[i] *= 0.5 * (1 - Math.cos(Math.PI * i / nr));
    return out;
  }
  function ofdmTxFrames(frames, pid, b, ri, fsOut = 48e3, leadS = 0.5, levelDb = 0, clip = null, spitze = "leistung") {
    if (!frames.length) throw new Error("OFDM: keine Rahmen.");
    if (!OFDM_MODS.includes(b) || !(ri >= 0 && ri < OFDM_RATES.length) || !(pid in OFDM_PROFILE_DEFS)) throw new Error("OFDM: unbekanntes Profil, Modulation oder Coderate.");
    const P2 = ofdmProfile(pid);
    if (fsOut < P2.fs) throw new Error(`OFDM: Profil P${pid} braucht mindestens sr = ${P2.fs}.`);
    const bodies = frames.map((fr) => {
      const { Xr, Xi } = frameSymbols(P2, fr[0], fr[1], b, ri, fr[2] || 0);
      return frameBody(P2, Xr, Xi, clip == null ? clipRatio(b, ri, spitze) : clip);
    });
    let e = 0;
    for (const v of bodies[0]) e += v * v;
    const parts = [leadTone(P2.fs, Math.floor((P2.klo + P2.khi) / 2) * P2.df, Math.sqrt(e / bodies[0].length), leadS), ...bodies, new Float64Array(Math.floor(0.03 * P2.fs))];
    let n = 0;
    for (const q of parts) n += q.length;
    let x = new Float64Array(n), o = 0;
    for (const q of parts) {
      x.set(q, o);
      o += q.length;
    }
    x = resampleFft(bandFilter(x, P2.fs, P2.fLo - 60, P2.fHi + 60), P2.fs, fsOut);
    const sil = Math.floor(0.05 * fsOut), out = new Float64Array(x.length + 2 * sil);
    out.set(x, sil);
    let mx = 0;
    for (const v of out) mx = Math.max(mx, Math.abs(v));
    const g = OFDM_PEAK * 10 ** (levelDb / 20) / (mx || 1);
    for (let i = 0; i < out.length; i++) out[i] *= g;
    return out;
  }
  var ofdmTx = (payload, ptype, pid, b, ri, fsOut = 48e3, leadS = 0.5, levelDb = 0, clip = null, tidx = 0, spitze = "leistung") => ofdmTxFrames([[payload, ptype, tidx]], pid, b, ri, fsOut, leadS, levelDb, clip, spitze);
  function ncorr(y, t) {
    const N = t.length, L = y.length;
    if (L < N + 1) return new Float64Array(1);
    let nfft = 1;
    while (nfft < L + N) nfft <<= 1;
    const ar = new Float64Array(nfft), ai = new Float64Array(nfft), br = new Float64Array(nfft), bi = new Float64Array(nfft);
    ar.set(y);
    br.set(t);
    const [Ar, Ai] = fft(ar, ai), [Br, Bi] = fft(br, bi);
    for (let i = 0; i < nfft; i++) {
      const r = Ar[i] * Br[i] + Ai[i] * Bi[i], q = Ai[i] * Br[i] - Ar[i] * Bi[i];
      Ar[i] = r;
      Ai[i] = q;
    }
    const [c] = fft(Ar, Ai, true);
    let tt = 0;
    for (const v of t) tt += v * v;
    const M = L - N + 1, out = new Float64Array(M), cs = new Float64Array(L + 1);
    for (let i = 0; i < L; i++) cs[i + 1] = cs[i] + y[i] * y[i];
    for (let i = 0; i < M; i++) out[i] = c[i] / nfft / Math.sqrt(Math.max(cs[i + N] - cs[i], 1e-20) * tt);
    return out;
  }
  function findPreambles(y, P2, thr = 0.35, maxc = 64) {
    const nc = ncorr(y, P2.ltsTime), N = P2.N;
    if (nc.length <= N) return { found: [], nc };
    const M = nc.length - N, groups = [];
    let cur = null, last = -1e9;
    for (let i = 0; i < M; i++) {
      const a = nc[i], b = nc[i + N];
      const met = Math.sign(a) === Math.sign(b) ? Math.min(Math.abs(a), Math.abs(b)) : 0;
      if (met >= thr) {
        if (cur && i - last <= 2 * N) {
          if (met > cur.met) {
            cur.met = met;
            cur.i = i;
          }
        } else {
          cur = { met, i };
          groups.push(cur);
        }
        last = i;
      }
    }
    groups.sort((p, q) => q.met - p.met);
    return { found: groups.slice(0, maxc).map((g) => [g.met, g.i]), nc };
  }
  function parabolic(v, i) {
    if (i > 0 && i < v.length - 1) {
      const a = Math.abs(v[i - 1]), b = Math.abs(v[i]), c = Math.abs(v[i + 1]), den = a - 2 * b + c;
      if (den !== 0) return i + 0.5 * (a - c) / den;
    }
    return i;
  }
  function besselI0(x) {
    let s = 1, t = 1;
    for (let k = 1; k < 60; k++) {
      t *= (x / (2 * k)) ** 2;
      s += t;
      if (t < 1e-17 * s) break;
    }
    return s;
  }
  var I08 = besselI0(8);
  function fracResample(y, start, step, count, taps = 48) {
    const half = taps / 2, out = new Float64Array(count), L = y.length;
    for (let j = 0; j < count; j++) {
      const pos = start + j * step, i0 = Math.floor(pos), fr = pos - i0;
      let s = 0;
      for (let m = -half + 1; m <= half; m++) {
        const idx = i0 + m;
        if (idx < 0 || idx >= L) continue;
        const d = m - fr, x = 1 - (d / (half + 0.5)) ** 2;
        if (x <= 0) continue;
        const kw = besselI0(8 * Math.sqrt(Math.min(1, x))) / I08;
        const sinc = d === 0 ? 1 : Math.sin(Math.PI * d) / (Math.PI * d);
        s += y[idx] * sinc * kw;
      }
      out[j] = s;
    }
    return out;
  }
  var cmul = (ar, ai, br, bi) => [ar * br - ai * bi, ar * bi + ai * br];
  var angle = (r, i) => Math.atan2(i, r);
  function preciseRho(y, P2, t0, tp, Dnom) {
    const N = P2.N, b0 = P2.backoff, a = Math.round(t0) - b0, c = Math.round(tp) - b0;
    if (a < 0 || c + N > y.length) return (tp - t0) / Dnom;
    const [Cr, Ci] = P2.fft(y, c), [Ar, Ai] = P2.fft(y, a);
    const crR = new Float64Array(P2.Nc), crI = new Float64Array(P2.Nc);
    for (let k = 0; k < P2.Nc; k++) {
      crR[k] = Cr[k] * Ar[k] + Ci[k] * Ai[k];
      crI[k] = Ci[k] * Ar[k] - Cr[k] * Ai[k];
    }
    let sr = 0, si = 0;
    for (let k = 1; k < P2.Nc; k++) {
      sr += crR[k] * crR[k - 1] + crI[k] * crI[k - 1];
      si += crI[k] * crR[k - 1] - crR[k] * crI[k - 1];
    }
    const frac = -angle(sr, si) * N / (2 * Math.PI), D = c - a + frac;
    if (Math.abs(D - (tp - t0)) > 2) return (tp - t0) / Dnom;
    return D / Dnom;
  }
  function unwrap(p) {
    const o = Float64Array.from(p);
    for (let i = 1; i < o.length; i++) {
      let d = o[i] - o[i - 1];
      d = d - 2 * Math.PI * Math.round(d / (2 * Math.PI));
      o[i] = o[i - 1] + d;
    }
    return o;
  }
  function win(y, P2, st) {
    const i = Math.floor(st);
    return P2.fft(y, i, st - i);
  }
  function driftFromPilots(y, P2, t0, S) {
    const N = P2.N, b0 = P2.backoff;
    const ok = (st) => Math.floor(st) >= 0 && Math.floor(st) + N <= y.length;
    if (!ok(t0 - b0) || !ok(t0 + N - b0)) return null;
    const [Ar, Ai] = win(y, P2, t0 - b0), [Br, Bi] = win(y, P2, t0 + N - b0);
    const Hr = new Float64Array(P2.Nc), Hi = new Float64Array(P2.Nc);
    for (let c = 0; c < P2.Nc; c++) {
      const nr = (Ar[c] + Br[c]) / 2, ni = (Ai[c] + Bi[c]) / 2, lr = P2.ltsR[c], li = P2.ltsI[c];
      Hr[c] = nr * lr + ni * li;
      Hi[c] = ni * lr - nr * li;
    }
    const ph = [], wt = [];
    for (let s = 0; s < S; s++) {
      const st = t0 + 2 * N + s * P2.Ns + P2.cp - b0;
      if (!ok(st)) break;
      const [Yr, Yi] = win(y, P2, st), pm = P2.pilotMask(s), Z = [], W2 = [];
      for (let c = 0; c < P2.Nc; c++) if (pm[c]) {
        const dr = Hr[c] * P2.pilotVal[c], di = Hi[c] * P2.pilotVal[c], dd = dr * dr + di * di || 1e-30;
        Z.push([(Yr[c] * dr + Yi[c] * di) / dd, (Yi[c] * dr - Yr[c] * di) / dd]);
        W2.push(Hr[c] * Hr[c] + Hi[c] * Hi[c]);
      }
      let sr = 0, si = 0;
      for (let j = 1; j < Z.length; j++) {
        const w = Math.sqrt(W2[j] * W2[j - 1]);
        sr += (Z[j][0] * Z[j - 1][0] + Z[j][1] * Z[j - 1][1]) * w;
        si += (Z[j][1] * Z[j - 1][0] - Z[j][0] * Z[j - 1][1]) * w;
      }
      ph.push(angle(sr, si));
      wt.push(Math.hypot(sr, si));
    }
    if (ph.length < 8) return null;
    const delay = Array.from(unwrap(ph), (v) => -v * N / (2 * Math.PI * PILOT_SPACING));
    let s0 = 0, s1 = 0, s2 = 0, t0_ = 0, t1 = 0;
    for (let i = 0; i < delay.length; i++) {
      const x = i * P2.Ns, w = wt[i] + 1e-12;
      s0 += w;
      s1 += w * x;
      s2 += w * x * x;
      t0_ += w * delay[i];
      t1 += w * x * delay[i];
    }
    const sl = (s0 * t1 - s1 * t0_) / (s0 * s2 - s1 * s1);
    if (!Number.isFinite(sl) || Math.abs(sl) > 6e-4) return null;
    return 1 + sl;
  }
  function smoothFreq(Hr, Hi, w = 9, wt = null) {
    const n = Hr.length;
    wt = wt || new Float64Array(n).fill(1);
    let sr = 0, si = 0;
    for (let i = 1; i < n; i++) {
      const g = Math.sqrt(wt[i] * wt[i - 1]);
      sr += (Hr[i] * Hr[i - 1] + Hi[i] * Hi[i - 1]) * g;
      si += (Hi[i] * Hr[i - 1] - Hr[i] * Hi[i - 1]) * g;
    }
    const slope = angle(sr, si), Gr = new Float64Array(n), Gi = new Float64Array(n);
    for (let i = 0; i < n; i++) {
      const c = Math.cos(slope * i), s = Math.sin(slope * i);
      Gr[i] = Hr[i] * c + Hi[i] * s;
      Gi[i] = Hi[i] * c - Hr[i] * s;
    }
    const oR = new Float64Array(n), oI = new Float64Array(n), h2 = w >> 1;
    for (let i = 0; i < n; i++) {
      const lo = Math.max(0, i - h2), hi = Math.min(n, i + h2 + 1);
      let c0r, c0i;
      if (hi - lo >= 5) {
        const M = [[0, 0, 0], [0, 0, 0], [0, 0, 0]], br = [0, 0, 0], bi = [0, 0, 0];
        for (let j = lo; j < hi; j++) {
          const x = j - i, ww = wt[j], v = [1, x, x * x];
          for (let a = 0; a < 3; a++) {
            br[a] += ww * v[a] * Gr[j];
            bi[a] += ww * v[a] * Gi[j];
            for (let b = 0; b < 3; b++) M[a][b] += ww * v[a] * v[b];
          }
        }
        c0r = solve3(M, br);
        c0i = solve3(M, bi);
      } else {
        let sw = 0;
        c0r = 0;
        c0i = 0;
        for (let j = lo; j < hi; j++) {
          sw += wt[j];
          c0r += wt[j] * Gr[j];
          c0i += wt[j] * Gi[j];
        }
        c0r /= sw || 1;
        c0i /= sw || 1;
      }
      const c = Math.cos(slope * i), s = Math.sin(slope * i);
      oR[i] = c0r * c - c0i * s;
      oI[i] = c0r * s + c0i * c;
    }
    return [oR, oI];
  }
  function solve3(M, b) {
    const det = (m) => m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0]) + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]);
    const D = det(M);
    if (Math.abs(D) < 1e-18) return b[0] / (M[0][0] || 1);
    const Mx = [[b[0], M[0][1], M[0][2]], [b[1], M[1][1], M[1][2]], [b[2], M[2][1], M[2][2]]];
    return det(Mx) / D;
  }
  function smoothTime(v, w = 9) {
    const n = v.length;
    if (w <= 1 || n < 3) return Float64Array.from(v);
    const h2 = w >> 1, out = new Float64Array(n);
    for (let i = 0; i < n; i++) {
      const lo = Math.max(0, i - h2), hi = Math.min(n, i + h2 + 1);
      let n0 = 0, sx = 0, sxx = 0, sy = 0, sxy = 0;
      for (let j = lo; j < hi; j++) {
        n0++;
        sx += j;
        sxx += j * j;
        sy += v[j];
        sxy += j * v[j];
      }
      const den = n0 * sxx - sx * sx, slope = den > 1e-9 ? (n0 * sxy - sx * sy) / den : 0;
      out[i] = (sy - slope * sx) / n0 + slope * i;
    }
    return out;
  }
  var Demod = class {
    constructor(y, P2, t0, S, span = 4) {
      this.P = P2;
      this.span = span;
      this.S = S;
      const N = P2.N, b0 = P2.backoff, Nc = P2.Nc;
      [this.L1r, this.L1i] = win(y, P2, t0 - b0);
      [this.L2r, this.L2i] = win(y, P2, t0 + N - b0);
      this.Yr = [];
      this.Yi = [];
      for (let s = 0; s < S; s++) {
        const [r, i] = win(y, P2, t0 + 2 * N + s * P2.Ns + P2.cp - b0);
        this.Yr.push(r);
        this.Yi.push(i);
      }
      this.refR = Array.from({ length: S }, () => new Float64Array(Nc));
      this.refI = Array.from({ length: S }, () => new Float64Array(Nc));
      this.rel = Array.from({ length: S }, () => new Uint8Array(Nc));
      for (let s = 0; s < S; s++) {
        const pm = P2.pilotMask(s);
        for (let c = 0; c < Nc; c++) if (pm[c]) {
          this.refR[s][c] = P2.pilotVal[c];
          this.rel[s][c] = 1;
        }
      }
      this.estimate();
    }
    estimate(iters = 3) {
      const P2 = this.P, N = P2.N, Nc = P2.Nc, S = this.S, kk = P2.k;
      const nr0 = new Float64Array(Nc), ni0 = new Float64Array(Nc);
      for (let c = 0; c < Nc; c++) {
        const sr = this.L1r[c] + this.L2r[c], si = this.L1i[c] + this.L2i[c], lr = P2.ltsR[c], li = P2.ltsI[c];
        nr0[c] = sr * lr + si * li;
        ni0[c] = si * lr - sr * li;
      }
      let [Hr, Hi] = smoothFreq(nr0.map((v) => v / 2), ni0.map((v) => v / 2));
      const G2 = Math.round(this.span * 20) + 1, grid = Float64Array.from({ length: G2 }, (_, g) => -this.span + 2 * this.span * g / (G2 - 1));
      let cntRel = 0;
      for (const r of this.rel) for (const v of r) cntRel += v;
      const dense = cntRel / (S * Nc) > 0.5, tw = dense ? 3 : 9;
      let gR = new Float64Array(S), gI = new Float64Array(S), tau = new Float64Array(S);
      const Cr = Array.from({ length: S }, () => new Float64Array(Nc)), Ci = Array.from({ length: S }, () => new Float64Array(Nc));
      const Er = new Float64Array(Nc * G2), Ei = new Float64Array(Nc * G2);
      for (let c = 0; c < Nc; c++) for (let g = 0; g < G2; g++) {
        const a = -2 * Math.PI * kk[c] * grid[g] / N;
        Er[c * G2 + g] = Math.cos(a);
        Ei[c * G2 + g] = Math.sin(a);
      }
      for (let it = 0; it < iters; it++) {
        const ang = new Float64Array(S), mag = new Float64Array(S);
        for (let s = 0; s < S; s++) {
          const rel = this.rel[s], Yr = this.Yr[s], Yi = this.Yi[s], rr = this.refR[s], ri = this.refI[s];
          const WZr = new Float64Array(Nc), WZi = new Float64Array(Nc);
          let Wsum = 0;
          for (let c = 0; c < Nc; c++) {
            if (!rel[c]) continue;
            const [dr, di] = cmul(Hr[c], Hi[c], rr[c], ri[c]), dd = dr * dr + di * di;
            if (!dd) continue;
            WZr[c] = Yr[c] * dr + Yi[c] * di;
            WZi[c] = Yi[c] * dr - Yr[c] * di;
            Wsum += dd;
          }
          let best = 0, bv = -1;
          const Fa = new Float64Array(G2);
          for (let g = 0; g < G2; g++) {
            let fr = 0, fi = 0;
            for (let c = 0; c < Nc; c++) {
              if (!WZr[c] && !WZi[c]) continue;
              const er = Er[c * G2 + g], ei = Ei[c * G2 + g];
              fr += WZr[c] * er - WZi[c] * ei;
              fi += WZr[c] * ei + WZi[c] * er;
            }
            Fa[g] = Math.hypot(fr, fi);
            if (Fa[g] > bv) {
              bv = Fa[g];
              best = g;
            }
          }
          const jj = Math.min(G2 - 2, Math.max(1, best)), a = Fa[jj - 1], b = Fa[jj], c3 = Fa[jj + 1], den = a - 2 * b + c3;
          const off = den !== 0 ? 0.5 * (a - c3) / den : 0;
          tau[s] = grid[jj] + off * (grid[1] - grid[0]);
          let sr = 0, si = 0;
          for (let c = 0; c < Nc; c++) {
            if (!WZr[c] && !WZi[c]) continue;
            const ph = -2 * Math.PI * kk[c] * tau[s] / N, er = Math.cos(ph), ei = Math.sin(ph);
            sr += WZr[c] * er - WZi[c] * ei;
            si += WZr[c] * ei + WZi[c] * er;
          }
          const d = Math.max(Wsum, 1e-12);
          gR[s] = sr / d;
          gI[s] = si / d;
          mag[s] = Math.hypot(gR[s], gI[s]);
          ang[s] = angle(gR[s], gI[s]);
        }
        const m2 = smoothTime(mag, tw), a2 = smoothTime(unwrap(ang), tw);
        tau = smoothTime(tau, tw);
        for (let s = 0; s < S; s++) {
          let r = m2[s] * Math.cos(a2[s]), i = m2[s] * Math.sin(a2[s]);
          if (Math.hypot(r, i) <= 1e-6) {
            r = 1e-6;
            i = 0;
          }
          gR[s] = r;
          gI[s] = i;
          for (let c = 0; c < Nc; c++) {
            const ph = 2 * Math.PI * kk[c] * tau[s] / N;
            [Cr[s][c], Ci[s][c]] = cmul(r, i, Math.cos(ph), Math.sin(ph));
          }
        }
        const numR = Float64Array.from(nr0), numI = Float64Array.from(ni0), den_ = new Float64Array(Nc).fill(2);
        for (let s = 0; s < S; s++) {
          const rel = this.rel[s];
          for (let c = 0; c < Nc; c++) {
            if (!rel[c]) continue;
            const [dr, di] = cmul(Cr[s][c], Ci[s][c], this.refR[s][c], this.refI[s][c]), dd = dr * dr + di * di;
            const wt = this.refR[s][c] ** 2 + this.refI[s][c] ** 2;
            if (dd) {
              numR[c] += wt * (this.Yr[s][c] * dr + this.Yi[s][c] * di) / dd;
              numI[c] += wt * (this.Yi[s][c] * dr - this.Yr[s][c] * di) / dd;
            }
            den_[c] += wt;
          }
        }
        [Hr, Hi] = smoothFreq(numR.map((v, c) => v / den_[c]), numI.map((v, c) => v / den_[c]), dense ? 3 : 9, den_);
      }
      this.Hr = Hr;
      this.Hi = Hi;
      this.Cr = Cr;
      this.Ci = Ci;
      this.tau = tau;
      const sumR = new Float64Array(Nc), cntC = new Float64Array(Nc), Rm = [];
      for (let s = 0; s < S; s++) {
        const row = new Float64Array(Nc);
        for (let c = 0; c < Nc; c++) {
          if (!this.rel[s][c]) continue;
          const [hc_r, hc_i] = cmul(Hr[c], Hi[c], Cr[s][c], Ci[s][c]), [pr, pi] = cmul(hc_r, hc_i, this.refR[s][c], this.refI[s][c]);
          const v = (this.Yr[s][c] - pr) ** 2 + (this.Yi[s][c] - pi) ** 2;
          row[c] = v;
          sumR[c] += v;
          cntC[c]++;
        }
        Rm.push(row);
      }
      let sig2 = new Float64Array(Nc);
      for (let c = 0; c < Nc; c++) sig2[c] = (sumR[c] + ((this.L1r[c] - this.L2r[c]) ** 2 + (this.L1i[c] - this.L2i[c]) ** 2) / 2) / (cntC[c] + 1);
      const pad = new Float64Array(Nc + 6);
      for (let i = 0; i < Nc + 6; i++) pad[i] = sig2[Math.min(Nc - 1, Math.max(0, i - 3))];
      let mH = 0;
      for (let c = 0; c < Nc; c++) mH += Hr[c] ** 2 + Hi[c] ** 2;
      mH /= Nc;
      const s2 = new Float64Array(Nc);
      for (let c = 0; c < Nc; c++) {
        let s = 0;
        for (let j = 0; j < 7; j++) s += pad[c + j];
        s2[c] = Math.max(s / 7, 1e-9 * mH);
      }
      this.sig2 = s2;
      this.eta = new Float64Array(S);
      for (let s = 0; s < S; s++) {
        let n = 0, t = 0;
        for (let c = 0; c < Nc; c++) if (this.rel[s][c]) {
          n++;
          t += Rm[s][c] / s2[c];
        }
        this.eta[s] = Math.max(1, n > 0 ? t / n : 1);
      }
    }
    /** mask: Array S von Uint8Array(Nc) – zeilenweise -> {xr, xi, v} */
    equalize(mask) {
      const xr = [], xi = [], v = [];
      for (let s = 0; s < this.S; s++) for (let c = 0; c < this.P.Nc; c++) {
        if (!mask[s][c]) continue;
        let [gr, gi] = cmul(this.Hr[c], this.Hi[c], this.Cr[s][c], this.Ci[s][c]);
        let g2 = gr * gr + gi * gi;
        if (Math.sqrt(g2) <= 1e-12) {
          gr = 1e-12;
          gi = 0;
          g2 = 1e-24;
        }
        xr.push((this.Yr[s][c] * gr + this.Yi[s][c] * gi) / g2);
        xi.push((this.Yi[s][c] * gr - this.Yr[s][c] * gi) / g2);
        v.push(this.sig2[c] * this.eta[s] / g2);
      }
      return { xr: Float64Array.from(xr), xi: Float64Array.from(xi), v: Float64Array.from(v) };
    }
    snrDb() {
      return Array.from(this.sig2, (s2, c) => 10 * Math.log10((this.Hr[c] ** 2 + this.Hi[c] ** 2) / s2));
    }
  };
  function dataMask(P2, S, first = 0) {
    return Array.from({ length: S }, (_, s) => {
      const m = new Uint8Array(P2.Nc);
      if (s >= first) {
        const pm = P2.pilotMask(s);
        for (let c = 0; c < P2.Nc; c++) m[c] = pm[c] ? 0 : 1;
      }
      return m;
    });
  }
  var clamp30 = (v) => Number.isNaN(v) ? 0 : v > 30 ? 30 : v < -30 ? -30 : v;
  function readHeader(y, P2, t0) {
    const H = frameDims(P2.pid, 1, 0, 0).H, dm = new Demod(y, P2, t0, H);
    const { xr, xi, v } = dm.equalize(dataMask(P2, H));
    const llr = qamLlr(xr, xi, v, 1).subarray(0, HDR_N), hs = hdrScrambler();
    for (let i = 0; i < HDR_N; i++) llr[i] = clamp30(llr[i]) * (1 - 2 * hs[i]);
    const r = ldpcCode(HDR_N, HDR_K, 5).decode(llr);
    if (!r.ok) return null;
    const hdr = hdrUnpack(r.hard.subarray(0, HDR_K));
    if (!hdr || hdr.pid !== P2.pid) return null;
    hdr.cw = r.hard;
    return hdr;
  }
  function sync(y, P2, t0, nc, S) {
    const N = P2.N, tPost = t0 + 2 * N + S * P2.Ns + P2.cp, D = tPost - t0, span = Math.floor(5e-4 * D) + 6;
    const lo = Math.floor(tPost) - span, hi = Math.floor(tPost) + span;
    let rho = 1;
    if (lo >= 0 && hi < nc.length) {
      let j = 0, bv = -1;
      for (let i = lo; i <= hi; i++) if (Math.abs(nc[i]) > bv) {
        bv = Math.abs(nc[i]);
        j = i;
      }
      if (bv > 0.25) {
        rho = preciseRho(y, P2, t0, parabolic(nc, j), D);
        if (Math.abs(rho - 1) > 6e-4) rho = 1;
      }
    }
    const margin = 4 * N, cnt = Math.ceil(tPost + N + 2 * margin - t0) + N;
    if (rho === 1 && S >= 8) {
      const r12 = driftFromPilots(y, P2, t0, S);
      if (r12 !== null && Math.abs(r12 - 1) > 2e-6) {
        const r2 = driftFromPilots(fracResample(y, t0 - margin * r12, r12, cnt), P2, margin, S);
        rho = r12 * (r2 !== null && Math.abs(r2 - 1) < 5e-5 ? r2 : 1);
      }
    }
    if (Math.abs(rho - 1) > 1e-6) return { y: fracResample(y, t0 - margin * rho, rho, cnt), t0: margin, rho };
    return { y, t0, rho };
  }
  function missingTail(y, P2, t0, S) {
    let n = 0;
    for (let s = 0; s < S; s++) if (t0 + 2 * P2.N + s * P2.Ns + P2.cp - P2.backoff + P2.N > y.length + 0.5) n++;
    return { n, secs: Math.max(0, (t0 + 2 * P2.N + S * P2.Ns - y.length) / P2.fs) };
  }
  var truncMsg = (secs) => `Die Aufnahme endet mitten im Rahmen (es fehlen ≈ ${Math.max(secs, 0.05).toFixed(1)} s)`;
  function frameDemod(y, P2, t0, hdr, dims, tag2) {
    const H = dims.H, dm = new Demod(y, P2, t0, dims.S), hs = hdrScrambler();
    let hpos = 0;
    for (let s = 0; s < H; s++) {
      const pm = P2.pilotMask(s), dc = [];
      for (let c = 0; c < P2.Nc; c++) if (!pm[c]) dc.push(c);
      const take = Math.min(dc.length, HDR_N - hpos), fill2 = prbsBits(cat(tag2, utf8("/hfill"), Uint8Array.of(s)), dc.length - take);
      for (let j = 0; j < dc.length; j++) {
        dm.refR[s][dc[j]] = 1 - 2 * (j < take ? hdr.cw[hpos + j] ^ hs[hpos + j] : fill2[j - take]);
        dm.refI[s][dc[j]] = 0;
        dm.rel[s][dc[j]] = 1;
      }
      hpos += take;
    }
    dm.estimate();
    return dm;
  }
  function decodePayload(dm, P2, hdr, dims, tag2) {
    const { b, ri } = hdr, { k, ncw, H, S } = dims, code = ldpcCode(LDPC_N, k), nbits = ncw * LDPC_N;
    const perm = interleaver(tag2, nbits), scr = prbsBits(cat(tag2, utf8("/scr")), nbits);
    const padBits = prbsBits(cat(tag2, utf8("/pad")), dims.nq * b - nbits);
    const dmask = dataMask(P2, S, H);
    let ndata = 0;
    for (const r of dmask) for (const v of r) ndata += v;
    const tailN = ndata - dims.nq;
    const [tR, tI] = tailN ? qamMap(prbsBits(cat(tag2, utf8("/tail")), tailN * b), b) : [new Float64Array(0), new Float64Array(0)];
    let lastOk = 0;
    for (let it = 0; it < 3; it++) {
      const { xr, xi, v } = dm.equalize(dmask);
      if (it === 0) {
        const n = Math.min(400, dims.nq), step = Math.max(1, Math.floor(dims.nq / n)), pts = new Float32Array(2 * n);
        for (let i = 0; i < n; i++) {
          pts[2 * i] = xr[i * step];
          pts[2 * i + 1] = xi[i * step];
        }
        LAST_CONST.seq++;
        LAST_CONST.b = b;
        LAST_CONST.pts = pts;
      }
      const L = qamLlr(xr, xi, v, b, dims.nq);
      const cwl = new Float64Array(nbits);
      for (let i = 0; i < nbits; i++) cwl[perm[i]] = clamp30(L[i]) * (1 - 2 * scr[i]);
      const hard = new Uint8Array(nbits), post = new Float64Array(nbits);
      let allOk = true;
      lastOk = 0;
      for (let w = 0; w < ncw; w++) {
        const seg = cwl.subarray(w * LDPC_N, (w + 1) * LDPC_N);
        for (let j = 0; j < k; j++) if (w * k + j >= dims.Lb) seg[j] = 30;
        for (let j = 0; j < LDPC_N; j++) seg[j] = clamp30(seg[j]);
        const r = code.decode(seg);
        hard.set(r.hard, w * LDPC_N);
        post.set(r.post, w * LDPC_N);
        if (r.ok) lastOk++;
        else allOk = false;
      }
      if (allOk) {
        const bits = new Uint8Array(dims.Lb);
        for (let w = 0, p = 0; w < ncw && p < dims.Lb; w++) for (let j = 0; j < k && p < dims.Lb; j++) bits[p++] = hard[w * LDPC_N + j];
        const by = new Uint8Array(dims.Lb / 8);
        for (let i = 0; i < dims.Lb; i++) by[i >> 3] |= bits[i] << 7 - (i & 7);
        const data = by.slice(0, -4), c = crc32(data);
        if ((by[by.length - 4] << 24 | by[by.length - 3] << 16 | by[by.length - 2] << 8 | by[by.length - 1]) >>> 0 !== c)
          throw new OFDMError("CRC-32 der Nutzdaten falsch");
        let corrected = 0;
        for (let i = 0; i < nbits; i++) if (cwl[i] < 0 !== (hard[i] === 1)) corrected++;
        return { data, passes: it + 1, corrected };
      }
      const qb = new Uint8Array(dims.nq * b), qrel = new Uint8Array(dims.nq);
      for (let i = 0; i < nbits; i++) {
        const j = perm[i];
        qb[i] = (post[j] < 0 ? 1 : 0) ^ scr[i];
      }
      qb.set(padBits, nbits);
      for (let q = 0; q < dims.nq; q++) {
        let ok = 1;
        for (let j = 0; j < b; j++) {
          const i = q * b + j;
          if (i < nbits && !(Math.abs(post[perm[i]]) > 6)) {
            ok = 0;
            break;
          }
        }
        qrel[q] = ok;
      }
      const [mr, mi] = qamMap(qb, b);
      let qi = 0;
      for (let s = 0; s < S; s++) for (let c = 0; c < P2.Nc; c++) {
        if (!dmask[s][c]) continue;
        if (qi < dims.nq) {
          dm.refR[s][c] = mr[qi];
          dm.refI[s][c] = mi[qi];
          dm.rel[s][c] = qrel[qi];
        } else {
          dm.refR[s][c] = tR[qi - dims.nq];
          dm.refI[s][c] = tI[qi - dims.nq];
          dm.rel[s][c] = 1;
        }
        qi++;
      }
      dm.estimate();
    }
    throw new OFDMError(`LDPC: ${ncw - lastOk} von ${ncw} Codewörtern nicht korrigierbar – Signal zu schwach/gestört`);
  }
  function streams(x, fsIn) {
    let m = 0;
    for (const v of x) m += v;
    m = x.length ? m / x.length : 0;
    const x0 = Float64Array.from(x, (v) => v - m), out = /* @__PURE__ */ new Map();
    for (const pid of PIDS) {
      const P2 = ofdmProfile(pid);
      if (fsIn < 2 * (P2.fHi + 100)) continue;
      if (!out.has(P2.fs)) out.set(P2.fs, bandFilter(resampleFft(x0, fsIn, P2.fs), P2.fs, 150, P2.fs / 2 - 150, 80));
    }
    return out;
  }
  function candidates(st, maxc = 4e3, thr = 0.35) {
    const cands = [];
    for (const pid of PIDS) {
      const P2 = ofdmProfile(pid);
      if (!st.has(P2.fs)) continue;
      const { found, nc } = findPreambles(st.get(P2.fs), P2, thr, maxc);
      for (const [met, i] of found) cands.push({ t: i / P2.fs, met, pid, i, nc });
    }
    cands.sort((a, b) => a.t - b.t || b.met - a.met);
    return cands;
  }
  function rxAll(x, fsIn, firstOnly) {
    const st = streams(x, fsIn), cands = candidates(st), frames = [], errs = [], busy = [];
    for (const cd of cands) {
      if (busy.some(([a, e]) => a - 0.01 <= cd.t && cd.t < e)) continue;
      const P2 = ofdmProfile(cd.pid), y = st.get(P2.fs), t0 = parabolic(cd.nc, cd.i);
      const hdr = readHeader(y, P2, t0);
      if (!hdr) continue;
      if (hdr.length > OFDM_MAX_PAYLOAD) {
        errs.push(new OFDMError("Kopf meldet eine unzulässige Länge"));
        continue;
      }
      const dims = frameDims(cd.pid, hdr.b, hdr.ri, hdr.length), tag2 = tagOf(cd.pid, hdr.b, hdr.ri, dims.ncw);
      const tEnd = cd.t + (2 * P2.N + dims.S * P2.Ns + P2.cp + P2.N) / P2.fs;
      let res;
      try {
        const mt = missingTail(y, P2, t0, dims.S);
        if (mt.n > Math.max(2, Math.floor(dims.D / 4))) throw new OFDMError(truncMsg(mt.secs));
        const sy = sync(y, P2, t0, cd.nc, dims.S);
        const dm = frameDemod(sy.y, P2, sy.t0, hdr, dims, tag2);
        const d = decodePayload(dm, P2, hdr, dims, tag2);
        const snr = dm.snrDb(), sorted = snr.slice().sort((a, b) => a - b);
        const med = sorted.length % 2 ? sorted[sorted.length >> 1] : (sorted[sorted.length / 2 - 1] + sorted[sorted.length / 2]) / 2;
        res = {
          payload: d.data,
          ptype: hdr.ptype,
          pid: cd.pid,
          b: hdr.b,
          ri: hdr.ri,
          tidx: hdr.tidx,
          passes: d.passes,
          corrected: d.corrected,
          snr_db: med,
          snr_carriers: snr,
          sco_ppm: (sy.rho - 1) * 1e6,
          metric: cd.met,
          symbols: dims.S,
          t_start: cd.t,
          t_end: tEnd
        };
      } catch (e) {
        if (e instanceof OFDMError) {
          errs.push(e);
          continue;
        }
        throw e;
      }
      frames.push(res);
      busy.push([cd.t, tEnd]);
      if (firstOnly) break;
    }
    return { frames, errs };
  }
  function ofdmRx(x, fsIn) {
    const { frames, errs } = rxAll(x, fsIn, true);
    if (frames.length) return frames[0];
    if (errs.length) throw new OFDMError("OFDM-Rahmen erkannt, aber nicht decodierbar: " + errs[errs.length - 1].message);
    throw new OFDMNotFound("Kein OFDM-Rahmen gefunden.");
  }
  function ofdmScan(x, fsIn) {
    const st = streams(x, fsIn), out = [];
    for (const cd of candidates(st)) {
      if (out.some((o) => o.t_start - 0.01 <= cd.t && cd.t < o.t_end)) continue;
      const P2 = ofdmProfile(cd.pid), y = st.get(P2.fs), hdr = readHeader(y, P2, parabolic(cd.nc, cd.i));
      if (!hdr || hdr.length > OFDM_MAX_PAYLOAD) continue;
      const dims = frameDims(cd.pid, hdr.b, hdr.ri, hdr.length);
      out.push({ t_start: cd.t, t_end: cd.t + (2 * P2.N + dims.S * P2.Ns + P2.cp + P2.N) / P2.fs, pid: cd.pid, hdr });
    }
    return out;
  }

  // src/funk/link.js
  var import_pako2 = __toESM(require_pako(), 1);

  // src/funk/channeltest.js
  var import_pako = __toESM(require_pako(), 1);
  var TEST_LEVELS_DB = [0, -6, -12];
  var TEST_PLAN = [...[0, 1, 2].flatMap((pid) => TEST_LEVELS_DB.map((l) => [pid, l])), [0, 0]];
  var TEST_NCW = { 0: 2, 1: 2, 2: 4 };
  var TEST_CLIP = 3.6;
  var FLUCT_CAP_DB = 33;
  var MAX_CTRL_BYTES = 8 << 10;
  var TP = /* @__PURE__ */ new Map();
  function testPayload(pid) {
    if (!TP.has(pid)) TP.set(pid, shake256(utf8(`Tropfen/OFDM/Kanaltest/v1|${pid}`), TEST_NCW[pid] * (LDPC_N / 2 / 8) - 4));
    return TP.get(pid);
  }
  var concat = (parts) => {
    let n = 0;
    for (const p of parts) n += p.length;
    const o = new Float64Array(n);
    let i = 0;
    for (const p of parts) {
      o.set(p, i);
      i += p.length;
    }
    return o;
  };
  var rms = (x) => {
    let e = 0;
    for (const v of x) e += v * v;
    return Math.sqrt(e / (x.length || 1));
  };
  function ofdmTestTx(fsOut = 48e3, leadS = 0.5, report = null, tids = null, levelDb = 0) {
    const segs = [];
    if (report) segs.push(ctrlSignal(report, fsOut));
    TEST_PLAN.forEach(([pid, lvl], i) => {
      if (tids && !tids.includes(i)) return;
      const P2 = ofdmProfile(pid);
      const { Xr, Xi } = frameSymbols(P2, testPayload(pid), PTYPE_TEST, 2, 0, i);
      const y = resampleFft(frameBody(P2, Xr, Xi, TEST_CLIP), P2.fs, fsOut);
      let mx = 0;
      for (const v of y) mx = Math.max(mx, Math.abs(v));
      const g2 = OFDM_PEAK * 10 ** (lvl / 20) / (mx || 1);
      segs.push(y.map((v) => v * g2));
    });
    const P0 = ofdmProfile(0);
    const lead = leadTone(fsOut, Math.floor((P0.klo + P0.khi) / 2) * P0.df, rms(segs[segs.length - 1]), leadS);
    const sil = new Float64Array(Math.floor(0.05 * fsOut));
    const x = concat([sil, lead, ...segs, new Float64Array(Math.floor(0.03 * fsOut)), sil]);
    const g = 10 ** (levelDb / 20);
    if (g !== 1) for (let i = 0; i < x.length; i++) x[i] *= g;
    return x;
  }
  var CTRL_MAGIC = Uint8Array.of(84, 67, 1);
  var CTRL_TYPES = ["bericht", "ruf", "daten", "nachschub", "ok"];
  function makeCtrl(obj) {
    if (!CTRL_TYPES.includes(obj.typ)) throw new Error("Steuerrahmen: unbekannter Typ");
    const z = import_pako.default.deflate(utf8(JSON.stringify(obj)), { level: 9 });
    const raw = new Uint8Array(3 + z.length);
    raw.set(CTRL_MAGIC);
    raw.set(z, 3);
    if (raw.length > MAX_CTRL_BYTES) throw new Error("Steuerrahmen zu groß");
    return raw;
  }
  function inflateLimited(b, limit) {
    let out;
    try {
      out = import_pako.default.inflate(b);
    } catch {
      throw new Error("unlesbar");
    }
    if (!out || out.length > limit) throw new Error("zu groß");
    return out;
  }
  function parseCtrl(p) {
    if (p.length > MAX_CTRL_BYTES || p[0] !== 84 || p[1] !== 67 || p[2] !== 1) throw new Error("kein Steuerrahmen");
    let obj;
    try {
      obj = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(inflateLimited(p.subarray(3), 64 << 10)));
    } catch {
      throw new Error("Steuerrahmen unlesbar");
    }
    if (!obj || typeof obj !== "object" || Array.isArray(obj) || !CTRL_TYPES.includes(obj.typ)) throw new Error("Steuerrahmen: unbekannter Typ");
    return obj;
  }
  var ctrlSignal = (obj, fsOut, leadS = 0, levelDb = 0) => ofdmTx(makeCtrl(obj), PTYPE_CTRL, 0, 2, 0, fsOut, leadS, levelDb);
  function reportFrom(meas, rec) {
    const b = rec.best, r2 = (v) => Math.round(v * 100) / 100;
    return {
      typ: "bericht",
      v: 1,
      margin: rec.margin,
      fluct: r2(rec.fluct || 0),
      empf: b == null ? null : { pid: b.pid, b: b.b, ri: b.ri, level_db: b.level_db, kbps: r2(b.kbps), reserve: r2(b.reserve), spitze: b.spitze || "leistung" },
      zeilen: rec.rows.map((r) => [r.pid, r.level_db, Math.round(r.snr_db * 10) / 10, r.b, r.ri, r2(r.kbps)])
    };
  }
  function reportRec(rep) {
    const e = rep && rep.empf;
    if (!e || typeof e !== "object") return null;
    const num = (v) => typeof v === "number" && Number.isFinite(v) ? v : NaN;
    const out = {
      pid: Math.trunc(num(e.pid)),
      b: Math.trunc(num(e.b)),
      ri: Math.trunc(num(e.ri)),
      level_db: num(e.level_db),
      kbps: e.kbps == null ? 0 : num(e.kbps),
      reserve: e.reserve == null ? 0 : num(e.reserve),
      spitze: e.spitze === "sauber" ? "sauber" : "leistung"
    };
    if ([out.pid, out.b, out.ri, out.level_db, out.kbps, out.reserve].some(Number.isNaN)) return null;
    if (!(out.pid in OFDM_PROFILE_DEFS) || !OFDM_MODS.includes(out.b) || !(out.ri >= 0 && out.ri < OFDM_RATES.length) || !(out.level_db >= -40 && out.level_db <= 0)) return null;
    return out;
  }
  function polyfit2(xs, ys) {
    const S = Array.from({ length: 5 }, (_, k) => xs.reduce((s, x) => s + x ** k, 0)), T2 = [0, 1, 2].map((k) => xs.reduce((s, x, i) => s + x ** k * ys[i], 0));
    const M = [[S[4], S[3], S[2]], [S[3], S[2], S[1]], [S[2], S[1], S[0]]], R = [T2[2], T2[1], T2[0]];
    return gauss3(M, R);
  }
  function gauss3(M, R) {
    const A = M.map((r, i) => [...r, R[i]]);
    for (let c = 0; c < 3; c++) {
      let p = c;
      for (let r = c + 1; r < 3; r++) if (Math.abs(A[r][c]) > Math.abs(A[p][c])) p = r;
      [A[c], A[p]] = [A[p], A[c]];
      if (Math.abs(A[c][c]) < 1e-300) return [0, 0, 0];
      for (let r = 0; r < 3; r++) if (r !== c) {
        const f = A[r][c] / A[c][c];
        for (let k = c; k < 4; k++) A[r][k] -= f * A[c][k];
      }
    }
    return [A[0][3] / A[0][0], A[1][3] / A[1][1], A[2][3] / A[2][2]];
  }
  var median = (a) => {
    const s = Array.from(a).sort((x, y) => x - y), n = s.length;
    return n ? n % 2 ? s[n >> 1] : (s[n / 2 - 1] + s[n / 2]) / 2 : NaN;
  };
  var std = (a) => {
    const m = a.reduce((s, v) => s + v, 0) / a.length;
    return Math.sqrt(a.reduce((s, v) => s + (v - m) ** 2, 0) / a.length);
  };
  function measureTestFrame(y, P2, t0, nc, hdr) {
    const { Xr, Xi, dims, tag: tag2 } = frameSymbols(P2, testPayload(P2.pid), PTYPE_TEST, 2, 0, hdr.tidx);
    if (missingTail(y, P2, t0, dims.S).n) throw new OFDMError("Aufnahme abgeschnitten");
    const sy = sync(y, P2, t0, nc, dims.S);
    const dm = frameDemod(sy.y, P2, sy.t0, hdr, dims, tag2);
    const { H, S } = dims, Nc = P2.Nc, dmask = dataMask(P2, S, H);
    const G2 = (s, c) => {
      const hr = dm.Hr[c], hi = dm.Hi[c], cr = dm.Cr[s][c], ci = dm.Ci[s][c];
      return [hr * cr - hi * ci, hr * ci + hi * cr];
    };
    const err = [];
    const sum = new Float64Array(Nc), cnt = new Float64Array(Nc);
    for (let s = H; s < S; s++) {
      const row = new Float64Array(Nc).fill(NaN);
      for (let c = 0; c < Nc; c++) {
        if (!dmask[s][c]) continue;
        const [gr, gi] = G2(s, c), pr = gr * Xr[s][c] - gi * Xi[s][c], pi = gr * Xi[s][c] + gi * Xr[s][c];
        const e = (dm.Yr[s][c] - pr) ** 2 + (dm.Yi[s][c] - pi) ** 2;
        row[c] = e;
        sum[c] += e;
        cnt[c]++;
      }
      err.push(row);
    }
    let sig2 = Array.from(sum, (v, c) => v / cnt[c]);
    const pad = Array.from({ length: Nc + 6 }, (_, i) => sig2[Math.min(Nc - 1, Math.max(0, i - 3))]);
    let mH = 0;
    for (let c = 0; c < Nc; c++) mH += dm.Hr[c] ** 2 + dm.Hi[c] ** 2;
    mH /= Nc;
    sig2 = sig2.map((_, c) => Math.max(pad.slice(c, c + 7).reduce((a, b) => a + b, 0) / 7, 1e-12 * mH));
    let eta = err.map((row) => {
      let t = 0, n = 0;
      for (let c = 0; c < Nc; c++) if (!Number.isNaN(row[c])) {
        t += row[c] / sig2[c];
        n++;
      }
      return t / n;
    });
    const me = eta.reduce((a, b) => a + b, 0) / eta.length;
    eta = eta.map((v) => v / me);
    const snr = [];
    for (let s = H; s < S; s++) {
      const row = new Float64Array(Nc);
      for (let c = 0; c < Nc; c++) {
        const [gr, gi] = G2(s, c);
        row[c] = (gr * gr + gi * gi) / (sig2[c] * eta[s - H]);
      }
      snr.push(row);
    }
    if (snr.some((r) => r.some((v) => !Number.isFinite(v)))) throw new OFDMError("Messung unbrauchbar");
    const ps = snr.map((r) => Math.min(10 * Math.log10(r.reduce((a, b) => a + b, 0) / Nc), FLUCT_CAP_DB));
    const xs = ps.map((_, i) => ps.length > 1 ? -1 + 2 * i / (ps.length - 1) : 0);
    let trend;
    if (ps.length >= 8) {
      const [a, b, c] = polyfit2(xs, ps);
      trend = xs.map((x) => a * x * x + b * x + c);
    } else trend = ps.map(() => median(ps));
    const dip = (Math.max(...trend) - Math.min(...trend)) / 2 - 2 * std(ps.map((v, i) => v - trend[i])) * Math.sqrt(3 / Math.max(ps.length, 1));
    const flat = [];
    for (const r of snr) for (const v of r) flat.push(v);
    const out = {
      pid: P2.pid,
      level_db: TEST_PLAN[hdr.tidx][1],
      tidx: hdr.tidx,
      snr,
      snr_db: 10 * Math.log10(median(flat)),
      sco_ppm: (sy.rho - 1) * 1e6,
      clicks: eta.filter((v) => v > 3).length / eta.length,
      decoded: true,
      sym_db: ps,
      dip: Math.max(0, dip)
    };
    try {
      decodePayload(dm, P2, hdr, dims, tag2);
    } catch (e) {
      if (e instanceof OFDMError) out.decoded = false;
      else throw e;
    }
    return out;
  }
  function ofdmTestRx(x, fsIn) {
    if (!x.length) throw new Error("Aufnahme ist leer.");
    let cl = 0;
    for (let i = 1; i < x.length; i++) if (Math.abs(x[i]) >= 0.98 && x[i] === x[i - 1]) cl++;
    const st = streams(x, fsIn), res = {};
    for (const cd of candidates(st, 8, 0.3)) {
      const P2 = ofdmProfile(cd.pid), y = st.get(P2.fs), t0 = parabolic(cd.nc, cd.i), hdr = readHeader(y, P2, t0);
      if (!hdr || hdr.ptype !== PTYPE_TEST || hdr.tidx >= TEST_PLAN.length || TEST_PLAN[hdr.tidx][0] !== cd.pid || hdr.b !== 2 || hdr.ri !== 0 || hdr.length !== testPayload(cd.pid).length || hdr.tidx in res) continue;
      try {
        res[hdr.tidx] = measureTestFrame(y, P2, t0, cd.nc, hdr);
      } catch (e) {
        if (!(e instanceof OFDMError) && !(e instanceof RangeError)) throw e;
      }
    }
    if (!Object.keys(res).length) throw new Error("In der Aufnahme wurde kein Kanaltest-Rahmen gefunden.");
    return { frames: res, clipped: x.length > 1 ? cl / (x.length - 1) : 0, fs: fsIn };
  }
  function hermgauss(n) {
    const d = new Float64Array(n), e = new Float64Array(n), z = Array.from({ length: n }, (_, i) => Float64Array.from({ length: n }, (_2, j) => i === j ? 1 : 0));
    for (let i = 1; i < n; i++) e[i - 1] = Math.sqrt(i / 2);
    for (let l = 0; l < n; l++) {
      let iter = 0, m;
      do {
        for (m = l; m < n - 1; m++) {
          const dd = Math.abs(d[m]) + Math.abs(d[m + 1]);
          if (Math.abs(e[m]) <= 1e-15 * dd) break;
        }
        if (m !== l) {
          if (iter++ > 60) break;
          let g = (d[l + 1] - d[l]) / (2 * e[l]), r = Math.hypot(g, 1);
          g = d[m] - d[l] + e[l] / (g + (g >= 0 ? Math.abs(r) : -Math.abs(r)));
          let s = 1, c = 1, p = 0, i;
          for (i = m - 1; i >= l; i--) {
            let f = s * e[i];
            const b = c * e[i];
            e[i + 1] = r = Math.hypot(f, g);
            if (r === 0) {
              d[i + 1] -= p;
              e[m] = 0;
              break;
            }
            s = f / r;
            c = g / r;
            g = d[i + 1] - p;
            r = (d[i] - g) * s + 2 * c * b;
            d[i + 1] = g + (p = s * r);
            g = c * r - b;
            for (let k = 0; k < n; k++) {
              f = z[k][i + 1];
              z[k][i + 1] = s * z[k][i] + c * f;
              z[k][i] = c * z[k][i] - s * f;
            }
          }
          if (r === 0 && i >= l) continue;
          d[l] -= p;
          e[l] = g;
          e[m] = 0;
        }
      } while (m !== l);
    }
    const idx = Array.from({ length: n }, (_, i) => i).sort((a, b) => d[a] - d[b]);
    return { x: idx.map((i) => d[i]), w: idx.map((i) => Math.sqrt(Math.PI) * z[0][i] ** 2) };
  }
  var HG = null;
  var MI = /* @__PURE__ */ new Map();
  function qamAxisPlain(b) {
    if (b === 1) return { lv: [1, -1], pat: [[0], [1]], h: 1 };
    const h2 = b / 2, L = 1 << h2, sc = Math.sqrt(2 * (L * L - 1) / 3), lv = [], pat = [];
    for (let i = 0; i < L; i++) {
      lv.push((2 * i - (L - 1)) / sc);
      const g = i ^ i >> 1;
      pat.push(Array.from({ length: h2 }, (_, j) => g >> h2 - 1 - j & 1));
    }
    return { lv, pat, h: h2 };
  }
  function miTable(b) {
    if (MI.has(b)) return MI.get(b);
    HG = HG || hermgauss(48);
    const { lv, pat, h: h2 } = qamAxisPlain(b), G2 = 241, grid = Float64Array.from({ length: G2 }, (_, i) => -10 + 0.25 * i), mi = new Float64Array(G2);
    const lse = (a) => {
      let mx2 = -Infinity;
      for (const v of a) if (v > mx2) mx2 = v;
      let s = 0;
      for (const v of a) s += Math.exp(v - mx2);
      return mx2 + Math.log(s);
    };
    for (let gi = 0; gi < G2; gi++) {
      const sd = Math.sqrt(1 / (2 * 10 ** (grid[gi] / 10))), s2 = 2 * sd * sd;
      for (let j = 0; j < h2; j++) {
        let acc = 0;
        for (let l = 0; l < lv.length; l++) {
          const sgn = pat[l][j] === 0 ? 1 : -1;
          for (let q = 0; q < HG.x.length; q++) {
            const y = lv[l] + Math.SQRT2 * sd * HG.x[q], d0 = [], d1 = [];
            for (let t = 0; t < lv.length; t++) (pat[t][j] === 0 ? d0 : d1).push(-((y - lv[t]) ** 2) / s2);
            const llr = lse(d0) - lse(d1), z = -sgn * llr;
            const lae = z > 0 ? z + Math.log1p(Math.exp(-z)) : Math.log1p(Math.exp(z));
            acc += HG.w[q] * lae / Math.LN2 / Math.sqrt(Math.PI);
          }
        }
        mi[gi] += 1 - acc / lv.length;
      }
      mi[gi] = Math.min(1, Math.max(0, mi[gi] / h2));
    }
    const mono = new Float64Array(G2);
    let mx = -Infinity;
    for (let i = 0; i < G2; i++) {
      mx = Math.max(mx, mi[i] + i * 1e-12);
      mono[i] = mx;
    }
    const r = { grid, mi, mono };
    MI.set(b, r);
    return r;
  }
  function interp(x, xp, fp) {
    if (x <= xp[0]) return fp[0];
    const n = xp.length;
    if (x >= xp[n - 1]) return fp[n - 1];
    let lo = 0, hi = n - 1;
    while (hi - lo > 1) {
      const m = lo + hi >> 1;
      if (xp[m] <= x) lo = m;
      else hi = m;
    }
    return fp[lo] + (fp[hi] - fp[lo]) * (x - xp[lo]) / (xp[hi] - xp[lo]);
  }
  var bicmMi = (b, snrDb) => {
    const t = miTable(b);
    return interp(snrDb, t.grid, t.mi);
  };
  var bicmSnrForMi = (b, mi) => {
    const t = miTable(b);
    return interp(mi, t.mono, t.grid);
  };
  var OFDM_REQ_SNR = { 1: [-0.7, 1.1, 1.9, 3.3, -2.9], 2: [2, 3.7, 4.9, 6.1, -0.2], 4: [7.4, 9.7, 10.7, 12.3, 5.2], 6: [11.5, 14.4, 15.9, 17.4, 9.3], 8: [15.9, 19.5, 20.8, 23, 13.7], 10: [20.3, 23.7, 26.2, 28.2, 18.1] };
  var OFDM_CLIP_FLOOR = { 1: [13.4, 13.4, 13.4, 13.4, 13.4], 2: [14.3, 14.3, 14.3, 14.3, 14.3], 4: [15.3, 16.3, 17.3, 19.5, 15.3], 6: [19.5, 21.9, 23.2, 24.5, 19.5], 8: [23.2, 25.8, 28.5, 31.2, 23.2], 10: [25.8, 31.2, 33.9, 36.6, 25.8] };
  var OFDM_PAPR_GAIN = { 1: [3.2, 3.2, 3.2, 3.3, 3.2], 2: [3, 3, 3, 3, 3], 4: [2.7, 2.5, 2.4, 1.9, 2.7], 6: [1.9, 1.6, 1.3, 1.1, 1.9], 8: [1.2, 1, 0.7, 0.5, 1.2], 10: [1, 0.7, 0.4, 0.2, 1] };
  var REQ_S = { 1: [-0.5, 0.8, 1.8, 3.1, -2.7], 2: [1.9, 3.8, 4.5, 6.1, -0.3], 4: [7.4, 9.7, 10.7, 12.2, 5.2], 6: [11.8, 14.7, 16.2, 17.7, 9.6], 8: [15.7, 19.6, 21.2, 23.1, 13.5], 10: [20.2, 24.4, 26.4, 28.5, 18] };
  var rep4 = (v) => [v, v, v, v, v];
  var FLOOR_S = { 1: rep4(21), 2: rep4(23.9), 4: rep4(29.6), 6: rep4(35.8), 8: rep4(39), 10: rep4(39.2) };
  var GAIN_S = { 1: rep4(1.6), 2: rep4(1.2), 4: rep4(0.6), 6: rep4(0.2), 8: rep4(0), 10: rep4(0) };
  var VARIANTS = { leistung: [OFDM_REQ_SNR, OFDM_CLIP_FLOOR, OFDM_PAPR_GAIN], sauber: [REQ_S, FLOOR_S, GAIN_S] };
  var GAIN_CAP_DB = 4;
  function ofdmEffSnr(snr, b, ri = 0, gainDb = 0, spitze = "leistung") {
    const fl = 10 ** (-VARIANTS[spitze][1][b][ri] / 10), g = 10 ** (gainDb / 10);
    let s = 0, n = 0;
    for (const row of snr) for (const v of row) {
      const x = Math.max(v, 1e-12) * g, q = 1 / (1 / x + fl);
      s += bicmMi(b, 10 * Math.log10(Math.max(q, 1e-6)));
      n++;
    }
    return bicmSnrForMi(b, s / n);
  }
  function noiseSlope(meas, pid) {
    const lv = {};
    for (const m of Object.values(meas.frames)) if (m.pid === pid) (lv[m.level_db] = lv[m.level_db] || []).push(Math.min(m.snr_db, 35));
    if (lv[0] && lv[-12]) return Math.min(1, Math.max(0, (Math.min(...lv[0]) - Math.min(...lv[-12])) / 12));
    return pid !== 0 ? noiseSlope(meas, 0) : 0;
  }
  var gainFactor = (sl) => Math.min(1, Math.max(0, (sl - 0.25) / 0.65));
  function ofdmFluctuation(meas) {
    const fr = Object.keys(meas.frames).map(Number).sort((a, b) => a - b).map((k) => meas.frames[k]);
    const dips = fr.filter((m) => m.snr_db >= 10).map((m) => m.dip);
    let f = dips.length ? Math.max(...dips) : 0;
    const same = fr.filter((m) => m.pid === TEST_PLAN[0][0] && m.level_db === TEST_PLAN[0][1]);
    if (same.length >= 2) f = Math.max(f, Math.abs(Math.min(same[0].snr_db, FLUCT_CAP_DB) - Math.min(same[same.length - 1].snr_db, FLUCT_CAP_DB)) - 1);
    return Math.min(6, Math.max(0, f));
  }
  function ofdmRecommend(meas, marginDb = 2, slopes = null, fluct = null, allowed = null) {
    fluct = fluct == null ? ofdmFluctuation(meas) : +fluct;
    const need = marginDb + fluct, groups = /* @__PURE__ */ new Map();
    for (const tidx of Object.keys(meas.frames).map(Number).sort((a, b) => a - b)) {
      const m = meas.frames[tidx], key3 = m.pid + "|" + m.level_db;
      if (!groups.has(key3)) groups.set(key3, []);
      groups.get(key3).push(m);
    }
    const given = slopes || {}, sl = {};
    for (const ms of groups.values()) {
      const pid = ms[0].pid;
      sl[pid] = pid in given ? given[pid] : noiseSlope(meas, pid);
    }
    const rows = [];
    const keys = [...groups.keys()].sort((a, b) => {
      const [pa, la] = a.split("|").map(Number), [pb, lb] = b.split("|").map(Number);
      return pa - pb || lb - la;
    });
    for (const key3 of keys) {
      const ms = groups.get(key3), pid = ms[0].pid, lvl = ms[0].level_db, gf = gainFactor(sl[pid]);
      let best2 = null;
      const eff = {};
      for (const b of OFDM_MODS) for (let ri = 0; ri < OFDM_RATES.length; ri++) {
        const kb = ofdmNetBps(pid, b, ri) / 1e3;
        for (const [spitze, [req, , gain]] of Object.entries(VARIANTS)) {
          const g = Math.min(gain[b][ri], GAIN_CAP_DB) * gf;
          const e = Math.min(...ms.map((m) => ofdmEffSnr(m.snr, b, ri, g, spitze))), res = e - req[b][ri];
          const ek = b + "," + ri;
          if (!(ek in eff) || res > eff[ek][1]) eff[ek] = [e, res, spitze];
          if (res >= need && (!allowed || allowed.has(`${pid},${b},${ri}`)) && (!best2 || kb > best2.kbps + 1e-9 || Math.abs(kb - best2.kbps) <= 1e-9 && res > best2.reserve))
            best2 = { b, ri, kbps: kb, reserve: res, gain: g, spitze };
        }
      }
      const row = { tidx: ms[0].tidx, pid, level_db: lvl, snr_db: Math.min(...ms.map((m) => m.snr_db)), decoded: ms.every((m) => m.decoded), b: null, ri: null, kbps: 0, reserve: null, gain: 0, spitze: "leistung" };
      if (best2) Object.assign(row, best2);
      rows.push(row);
    }
    const ok = rows.filter((r) => r.b != null);
    let best = null;
    for (const r of ok) {
      const k = [Math.round(r.kbps * 1e6), Math.round(r.reserve * 2), r.level_db];
      if (!best) {
        best = r;
        continue;
      }
      const kb = [Math.round(best.kbps * 1e6), Math.round(best.reserve * 2), best.level_db];
      if (k[0] > kb[0] || k[0] === kb[0] && (k[1] > kb[1] || k[1] === kb[1] && k[2] > kb[2])) best = r;
    }
    return { rows, best, margin: marginDb, fluct, slopes: sl };
  }

  // src/funk/session.js
  var MAX_SESSION_BYTES = 4 << 20;
  var MAX_FOUNTAIN_K = 512;
  var EXP = new Uint8Array(512);
  var LOG = new Uint8Array(256);
  (() => {
    let x = 1;
    for (let i = 0; i < 255; i++) {
      EXP[i] = x;
      LOG[x] = i;
      x <<= 1;
      if (x & 256) x ^= 285;
    }
    for (let i = 255; i < 510; i++) EXP[i] = EXP[i - 255];
  })();
  var ginv = (a) => EXP[(255 - LOG[a]) % 255];
  function mulRow(c, src) {
    const o = new Uint8Array(src.length);
    if (!c) return o;
    const lc = LOG[c];
    for (let i = 0; i < src.length; i++) {
      const v = src[i];
      o[i] = v ? EXP[(lc + LOG[v]) % 255] : 0;
    }
    return o;
  }
  var u32be2 = (v) => Uint8Array.of(v >>> 24, v >>> 16 & 255, v >>> 8 & 255, v & 255);
  function repairCoeffs(sid, esi, K) {
    const c = shake256(cat(utf8("Tropfen/fountain/v1|"), sid, u32be2(esi)), K);
    if (!c.some((v) => v)) c[esi % K] = 1;
    return c;
  }
  function encodeSymbol(source, sid, esi) {
    const K = source.length;
    if (esi < K) return source[esi];
    const c = repairCoeffs(sid, esi, K), acc = new Uint8Array(source[0].length);
    for (let j = 0; j < K; j++) if (c[j]) {
      const r = mulRow(c[j], source[j]);
      for (let i = 0; i < acc.length; i++) acc[i] ^= r[i];
    }
    return acc;
  }
  function solve(A, B) {
    const r = A.length, m = A[0].length, M = A.map((row2, i) => {
      const o = new Uint8Array(m + B[i].length);
      o.set(row2);
      o.set(B[i], m);
      return o;
    });
    let row = 0;
    for (let col = 0; col < m; col++) {
      let p = -1;
      for (let i = row; i < r; i++) if (M[i][col]) {
        p = i;
        break;
      }
      if (p < 0) return null;
      if (p !== row) [M[row], M[p]] = [M[p], M[row]];
      M[row] = mulRow(ginv(M[row][col]), M[row]);
      for (let i = 0; i < r; i++) if (i !== row && M[i][col]) {
        const t = mulRow(M[i][col], M[row]);
        for (let k = 0; k < t.length; k++) M[i][k] ^= t[k];
      }
      row++;
    }
    return M.slice(0, m).map((x) => x.slice(m));
  }
  var FountainDecoder = class {
    constructor(K, T2, sid) {
      this.K = K;
      this.T = T2;
      this.sid = sid;
      this.src = /* @__PURE__ */ new Map();
      this.rep = /* @__PURE__ */ new Map();
      this.result = null;
    }
    get have() {
      return this.src.size + this.rep.size;
    }
    missing() {
      return this.result ? 0 : this.have < this.K ? this.K - this.have : 1;
    }
    add(esi, data) {
      if (this.result) return true;
      if (data.length !== this.T) throw new Error("Fountain: Paketlänge passt nicht zur Sitzung");
      (esi < this.K ? this.src : this.rep).set(esi, data);
      return this._try();
    }
    _try() {
      const { K, T: T2 } = this;
      if (this.src.size === K) {
        this.result = cat(...Array.from({ length: K }, (_, i) => this.src.get(i)));
        return true;
      }
      if (this.have < K) return false;
      const miss = [];
      for (let i = 0; i < K; i++) if (!this.src.has(i)) miss.push(i);
      const reps = [...this.rep.keys()].sort((a, b) => a - b), A = [], B = [];
      for (const esi of reps) {
        const c = repairCoeffs(this.sid, esi, K), acc = Uint8Array.from(this.rep.get(esi));
        for (const [j, v] of this.src) if (c[j]) {
          const t = mulRow(c[j], v);
          for (let i = 0; i < T2; i++) acc[i] ^= t[i];
        }
        B.push(acc);
        A.push(Uint8Array.from(miss, (j) => c[j]));
      }
      const X = solve(A, B);
      if (!X) return false;
      const out = new Map(this.src);
      miss.forEach((j, k) => out.set(j, X[k]));
      this.result = cat(...Array.from({ length: K }, (_, i) => out.get(i)));
      return true;
    }
  };
  var ITYPE_RAW = 1;
  var ITYPE_TEXT = 2;
  var ITYPE_FILE = 8;
  var ITYPE_NAMES = { 1: "Stufe-2/3-Nachricht", 2: "Stufe-1-Text", 3: "Schlüsselbund", 8: "Datei" };
  var SESSION_HEAD = 24;
  function packPacket(itype, sid, total, K, T2, esi, data) {
    const h2 = new Uint8Array(SESSION_HEAD), dv = new DataView(h2.buffer);
    h2[0] = 84;
    h2[1] = 70;
    h2[2] = 1;
    h2[3] = itype;
    h2.set(sid, 4);
    dv.setUint32(12, total);
    dv.setUint16(16, K);
    h2[18] = T2 >>> 16;
    h2[19] = T2 >>> 8 & 255;
    h2[20] = T2 & 255;
    h2[21] = esi >>> 16;
    h2[22] = esi >>> 8 & 255;
    h2[23] = esi & 255;
    return cat(h2, data);
  }
  function unpackPacket(p) {
    if (p.length < SESSION_HEAD || p[0] !== 84 || p[1] !== 70 || p[2] !== 1) throw new Error("Sitzungspaket: unbekanntes Format");
    const dv = new DataView(p.buffer, p.byteOffset, p.byteLength);
    const itype = p[3], sid = p.slice(4, 12), total = dv.getUint32(12), K = dv.getUint16(16);
    const T2 = p[18] << 16 | p[19] << 8 | p[20], esi = p[21] << 16 | p[22] << 8 | p[23];
    if (!(itype in ITYPE_NAMES) || K < 1 || K > MAX_FOUNTAIN_K || T2 < 1 || p.length !== SESSION_HEAD + T2) throw new Error("Sitzungspaket: ungültige Kopfdaten");
    if (total > K * T2 || total > MAX_SESSION_BYTES || (K - 1) * T2 >= Math.max(total, 1) && K > 1) throw new Error("Sitzungspaket: Längenangaben widersprüchlich");
    return { itype, sid, total, K, T: T2, esi, data: p.slice(SESSION_HEAD) };
  }
  function frameCapacity(pid, b, ri, frameS) {
    const [n, d] = OFDM_RATES[ri], k = Math.floor(LDPC_N * n / d);
    const perCw = ofdmFrameSeconds(pid, b, ri, Math.floor(k * 3 / 8)) - ofdmFrameSeconds(pid, b, ri, Math.floor(k * 2 / 8));
    const ncw = Math.max(1, Math.round(Math.max(frameS - 0.25, 0.5) / Math.max(perCw, 1e-3)));
    return Math.floor(ncw * k / 8) - 4 - SESSION_HEAD;
  }
  var OutSession = class {
    constructor(payload, itype, pid, b, ri, frameS = 12, spitze = "leistung") {
      if (!payload.length) throw new Error("Sitzung: leere Nutzlast");
      if (payload.length > MAX_SESSION_BYTES) throw new Error("Sitzung: zu groß");
      Object.assign(this, { payload, itype, pid, b, ri, spitze });
      let K = Math.max(1, Math.ceil(payload.length / frameCapacity(pid, b, ri, frameS)));
      if (K > MAX_FOUNTAIN_K) K = MAX_FOUNTAIN_K;
      const T2 = Math.ceil(payload.length / K);
      this.K = K;
      this.T = T2;
      this.sid = randomBytes(8);
      const buf = new Uint8Array(K * T2);
      buf.set(payload);
      this.source = Array.from({ length: K }, (_, i) => buf.subarray(i * T2, (i + 1) * T2));
      this.nextEsi = K;
    }
    packet(esi) {
      return packPacket(this.itype, this.sid, this.payload.length, this.K, this.T, esi, encodeSymbol(this.source, this.sid, esi));
    }
    firstBatch(extraPct) {
      const n = extraPct <= 0 ? 0 : Math.max(1, Math.ceil(this.K * extraPct / 100));
      return [...Array.from({ length: this.K }, (_, i) => i), ...this.more(n)];
    }
    more(n) {
      const o = [];
      for (let i = 0; i < Math.max(0, n); i++) o.push(this.nextEsi + i);
      this.nextEsi += Math.max(0, n);
      return o;
    }
    frameSeconds() {
      return ofdmFrameSeconds(this.pid, this.b, this.ri, SESSION_HEAD + this.T);
    }
    signals(esis, fsOut, leadS, levelDb, maxWavS = 0, firstLeadS = null, firstExtraS = 0) {
      const per = this.frameSeconds();
      let nFirst, nPer;
      if (maxWavS > 0) {
        const lead0 = firstLeadS == null ? leadS : firstLeadS;
        nFirst = Math.max(1, Math.floor((maxWavS - lead0 - firstExtraS - 0.15) / per));
        nPer = Math.max(1, Math.floor((maxWavS - leadS - 0.15) / per));
      } else nFirst = nPer = Math.max(1, esis.length);
      const groups = [esis.slice(0, nFirst)];
      for (let i = nFirst; i < esis.length; i += nPer) groups.push(esis.slice(i, i + nPer));
      return groups.map((g, gi) => ofdmTxFrames(
        g.map((e) => [this.packet(e), PTYPE_FOUNTAIN]),
        this.pid,
        this.b,
        this.ri,
        fsOut,
        gi === 0 && firstLeadS != null ? firstLeadS : leadS,
        levelDb,
        null,
        this.spitze
      ));
    }
  };
  var SessionCollector = class {
    constructor() {
      this.sessions = /* @__PURE__ */ new Map();
    }
    add(packet) {
      const p = unpackPacket(packet), key3 = hex(p.sid);
      let st = this.sessions.get(key3);
      if (!st) {
        st = { dec: new FountainDecoder(p.K, p.T, p.sid), itype: p.itype, total: p.total, K: p.K, T: p.T, sid: p.sid };
        this.sessions.set(key3, st);
      } else if (st.K !== p.K || st.T !== p.T || st.total !== p.total || st.itype !== p.itype) throw new Error("Sitzungspaket widerspricht früheren Paketen derselben Sitzung");
      return [st.dec.add(p.esi, p.data), st];
    }
    payload(st) {
      return st.dec.result.slice(0, st.total);
    }
    missingText(st) {
      return `Sitzung ${hex(st.sid).slice(0, 8)} (${ITYPE_NAMES[st.itype] || "?"}): ${st.dec.have} von ${st.K} nötigen Paketen – es fehlen noch ${st.dec.missing()}.`;
    }
  };

  // src/funk/live.js
  var PROBE_TIDS = [0, 2, 3, 6];
  var ROBUST_MODE = [0, 2, 0];
  function probeSeconds(tids = PROBE_TIDS) {
    let s = 0;
    for (const t of tids) {
      const pid = TEST_PLAN[t][0];
      s += ofdmFrameSeconds(pid, 2, 0, testPayload(pid).length);
    }
    return s;
  }
  var concat2 = (parts) => {
    let n = 0;
    for (const p of parts) n += p.length;
    const o = new Float64Array(n);
    let i = 0;
    for (const p of parts) {
      o.set(p, i);
      i += p.length;
    }
    return o;
  };
  function percentile(a, q) {
    const s = a.slice().sort((x, y) => x - y);
    if (!s.length) return NaN;
    const p = (s.length - 1) * q / 100, lo = Math.floor(p), hi = Math.ceil(p);
    return s[lo] + (s[hi] - s[lo]) * (p - lo);
  }
  var StreamReceiver = class {
    constructor(fs, maxFrameS = 300) {
      this.fs = fs | 0;
      this.maxFrameS = maxFrameS;
      this.buf = new Float32Array(0);
      this.chunks = [];
      this.base = 0;
      this.cursor = 0;
      this.total = 0;
      this.muteUntil = 0;
      this.pendingEnd = null;
      this.levels = [];
    }
    now() {
      return this.total / this.fs;
    }
    feed(block) {
      if (!block.length) return;
      let b = Float32Array.from(block);
      if (this.muteUntil > this.total) {
        const k = Math.min(b.length, this.muteUntil - this.total);
        b.fill(0, 0, k);
      } else {
        let p = 0;
        for (const v of b) p += v * v;
        p /= b.length;
        this.levels.push([this.total, 10 * Math.log10(p + 1e-14)]);
        while (this.levels.length && this.levels[0][0] < this.total - 30 * this.fs) this.levels.shift();
      }
      this.chunks.push(b);
      this.total += b.length;
    }
    mute(seconds) {
      this.muteUntil = Math.max(this.muteUntil, this.total + Math.floor(seconds * this.fs));
    }
    busy() {
      return this.pendingEnd !== null && this.total < this.pendingEnd;
    }
    carrier() {
      const lv = this.levels.filter(([s]) => s >= this.total - Math.floor(0.3 * this.fs)).map((x) => x[1]);
      if (this.levels.length < 20 || !lv.length) return false;
      const floor = percentile(this.levels.map((x) => x[1]), 10);
      const now = 10 * Math.log10(lv.reduce((a, l) => a + 10 ** (l / 10), 0) / lv.length);
      return now > floor + 10 && now > -55;
    }
    channelBusy() {
      return this.busy() || this.carrier();
    }
    levelDb() {
      const n = Math.floor(0.3 * this.fs), parts = [];
      let have = 0;
      for (const c of [...this.chunks, this.buf].reverse()) {
        const t = c.subarray(Math.max(0, c.length - (n - have)));
        parts.push(t);
        have += t.length;
        if (have >= n) break;
      }
      let e = 0, k = 0;
      for (const p of parts) for (const v of p) {
        e += v * v;
        k++;
      }
      return 20 * Math.log10(Math.max(k ? Math.sqrt(e / k) : 0, 1e-6));
    }
    _merge() {
      if (!this.chunks.length) return;
      let n = this.buf.length;
      for (const c of this.chunks) n += c.length;
      const o = new Float32Array(n);
      o.set(this.buf);
      let i = this.buf.length;
      for (const c of this.chunks) {
        o.set(c, i);
        i += c.length;
      }
      this.buf = o;
      this.chunks = [];
    }
    poll() {
      const fs = this.fs, end = this.total;
      if (this.pendingEnd !== null && end < this.pendingEnd) return [];
      if (end - this.cursor < Math.floor(0.4 * fs)) return [];
      this._merge();
      const a = Math.max(this.base, this.cursor - Math.floor(0.3 * fs));
      const heads = ofdmScan(Float64Array.from(this.buf.subarray(a - this.base)), fs);
      const out = [];
      let newCursor = Math.max(this.cursor, end - Math.floor(0.8 * fs));
      this.pendingEnd = null;
      for (const h2 of heads) {
        const sAbs = a + Math.floor(h2.t_start * fs), eAbs = a + Math.ceil(h2.t_end * fs);
        if (eAbs <= this.cursor + Math.floor(0.05 * fs)) continue;
        const item = { t_start: sAbs / fs, t_end: eAbs / fs, hdr: h2.hdr, pid: h2.pid };
        if ((eAbs - sAbs) / fs > this.maxFrameS) {
          item.error = `Rahmen zu lang für den Live-Empfang (${Math.round((eAbs - sAbs) / fs)} s).`;
          out.push(item);
          newCursor = Math.max(newCursor, sAbs + Math.floor(0.1 * fs));
          continue;
        }
        if (eAbs + Math.floor(0.15 * fs) > end) {
          newCursor = Math.max(this.cursor, sAbs - Math.floor(0.25 * fs));
          this.pendingEnd = eAbs + Math.floor(0.15 * fs);
          break;
        }
        const lo = Math.max(this.base, sAbs - Math.floor(0.3 * fs)), hi = Math.min(end, eAbs + Math.floor(0.15 * fs));
        const region = Float64Array.from(this.buf.subarray(lo - this.base, hi - this.base));
        try {
          if (h2.hdr.ptype === PTYPE_TEST) item.test = ofdmTestRx(region, fs);
          else {
            const r = ofdmRx(region, fs);
            delete r.t_start;
            delete r.t_end;
            Object.assign(item, r);
          }
        } catch (e) {
          if (e instanceof OFDMError || e instanceof Error) item.error = e.message;
          else throw e;
        }
        out.push(item);
        newCursor = Math.max(newCursor, eAbs);
      }
      this.cursor = newCursor;
      const drop = this.cursor - Math.floor(1 * fs) - this.base;
      if (drop > 0) {
        this.buf = this.buf.slice(drop);
        this.base += drop;
      }
      return out;
    }
  };
  var LiveEngine = class {
    constructor(fs = 48e3, leadS = 0.5, levelDb = 0, guardS = 1, maxFrameS = 300) {
      this.fs = fs | 0;
      this.rx = new StreamReceiver(fs, maxFrameS);
      this.collector = new SessionCollector();
      this.leadS = leadS;
      this.levelDb = levelDb;
      this.guardS = guardS;
      this.autoReply = false;
      this.sender = null;
      this.tx = [];
      this.events = [];
      this.probe = null;
      this.incoming = /* @__PURE__ */ new Map();
    }
    now() {
      return this.rx.now();
    }
    feed(b) {
      this.rx.feed(b);
    }
    send(signal2, what) {
      this.tx.push([signal2, what]);
    }
    log(text) {
      this.events.push(["log", text]);
    }
    _jitter() {
      if (!this.station) this.station = hex(randomBytes(2));
      return parseInt(this.station, 16) % 8 * 0.25;
    }
    // (50) versetzt antworten
    idle(t, after) {
      return t >= after + this.guardS && !this.rx.channelBusy();
    }
    channelBusy() {
      return this.rx.channelBusy();
    }
    startSender(s) {
      this.sender = s;
      s.start();
    }
    step() {
      for (const it of this.rx.poll()) this._handle(it);
      const t = this.now();
      if (this.sender) this.sender.tick(t);
      if (this.autoReply) this._responderTick(t);
      const out = this.events;
      this.events = [];
      return out;
    }
    _handle(it) {
      if ("error" in it) {
        this.events.push(["fehler", it]);
        return;
      }
      if ("test" in it) {
        this.events.push(["test", it]);
        this._probeAdd(it);
        return;
      }
      const pt = it.ptype;
      if (pt === PTYPE_CTRL) {
        let obj;
        try {
          obj = parseCtrl(it.payload);
        } catch (e) {
          this.events.push(["fehler", { ...it, error: e.message }]);
          return;
        }
        this.events.push(["steuer", obj]);
        if (this.sender) this.sender.onCtrl(obj, it.t_end);
        if (this.autoReply) this._responderCtrl(obj, it);
      } else if (pt === PTYPE_FOUNTAIN) {
        let done, st;
        try {
          [done, st] = this.collector.add(it.payload);
        } catch (e) {
          this.events.push(["fehler", { ...it, error: e.message }]);
          return;
        }
        const sid = hex(st.sid);
        if (!this.incoming.has(sid)) this.incoming.set(sid, { end: null, last_end: 0, done: false, replied: false });
        const inc = this.incoming.get(sid);
        inc.last_end = Math.max(inc.last_end, it.t_end);
        if (done) {
          if (inc.done) inc.replied = false;
          else {
            inc.done = true;
            inc.replied = false;
            this.events.push(["sitzung", { itype: st.itype, payload: this.collector.payload(st), sid, pakete: st.dec.have, K: st.K, info: it }]);
          }
        } else this.events.push(["sitzung_teil", this.collector.missingText(st)]);
      } else if (pt === PTYPE_LINK) return;
      else this.events.push(["nachricht", it]);
    }
    _sendCtrl(obj, what) {
      this.send(ctrlSignal(obj, this.fs, this.leadS, this.levelDb), what);
    }
    _responderCtrl(obj, it) {
      if (obj.typ === "ruf") {
        const tids = (Array.isArray(obj.probe) ? obj.probe : []).filter((t) => Number.isInteger(t) && t >= 0 && t < TEST_PLAN.length).slice(0, TEST_PLAN.length);
        this.probe = { sid: String(obj.sid ?? "").slice(0, 32), tids: new Set(tids), meas: {}, last_end: it.t_end, deadline: it.t_end + probeSeconds(tids) + 2.5 };
        this.log(`Ruf empfangen – messe die Probe (${tids.length} Testrahmen).`);
      } else if (obj.typ === "daten") {
        const sid = String(obj.sid ?? "").slice(0, 32), dauer = obj.dauer;
        if (!(typeof dauer === "number" && dauer >= 0 && dauer < 3600)) return;
        if (!this.incoming.has(sid)) this.incoming.set(sid, { end: null, last_end: 0, done: false, replied: false });
        const inc = this.incoming.get(sid);
        inc.end = it.t_end + dauer;
        inc.last_end = Math.max(inc.last_end, it.t_end);
        inc.replied = false;
      }
    }
    _probeAdd(it) {
      const p = this.probe;
      if (!p) return;
      for (const [k, m] of Object.entries(it.test.frames)) if (p.tids.has(+k)) p.meas[k] = m;
      p.last_end = Math.max(p.last_end, it.t_end);
    }
    _responderTick(t) {
      const p = this.probe;
      if (p && !this.rx.channelBusy() && (Object.keys(p.meas).length >= p.tids.size && [...p.tids].every((x) => x in p.meas) && this.idle(t, p.last_end) || t > p.deadline)) {
        this.probe = null;
        const meas = { frames: p.meas, clipped: 0, fs: this.fs };
        const rep = Object.keys(p.meas).length ? reportFrom(meas, ofdmRecommend(meas)) : { typ: "bericht", v: 1, empf: null, zeilen: [], margin: 2, fluct: 0 };
        rep.sid = p.sid;
        const r = reportRec(rep);
        this.log("Bericht gesendet: " + (r ? `P${r.pid}, ${r.b} Bit/Symbol, Rate-Index ${r.ri} (${r.kbps.toFixed(1)} kbit/s)` : "keine Einstellung sicher"));
        this._sendCtrl(rep, "Antwort: Bericht zur Probe");
      }
      for (const [sid, inc] of this.incoming) {
        if (inc.replied) continue;
        const ref = Math.max(inc.end || 0, inc.last_end);
        if (inc.done) {
          if (this.idle(t, ref + this._jitter())) {
            inc.replied = true;
            this._sendCtrl({ typ: "ok", sid, von: this.station }, "Antwort: OK (vollständig)");
          }
        } else if (t >= ref + this._jitter() + (inc.end !== null ? this.guardS + 1 : 3) && !this.rx.channelBusy()) {
          const sess = [...this.collector.sessions.values()].find((s) => hex(s.sid) === sid);
          const fehlen = sess ? sess.dec.missing() : -1;
          inc.replied = true;
          this.log(`Nachschub angefordert: es fehlen ${fehlen >= 0 ? fehlen : "alle"} Pakete.`);
          this._sendCtrl({ typ: "nachschub", sid, fehlen, von: this.station }, "Antwort: Nachschub anfordern");
        }
      }
    }
  };
  var LiveSender = class {
    constructor(eng, payload, itype, { mode = null, probe = true, extraPct = 10, frameS = 8, maxRounds = 4, timeoutS = 10, maxWavS = 0, confirm = true } = {}) {
      if (!probe && !mode) throw new Error("Live-Senden: ohne Probe wird eine Einstellung gebraucht.");
      Object.assign(this, { eng, payload, itype, mode, probe, extraPct, frameS, maxRounds, timeoutS, maxWavS, confirm });
      this.state = "neu";
      this.rounds = 0;
      this.probes = 0;
      this.sess = null;
      this.tWait = null;
      this.todo = null;
      this.sid = hex(randomBytes(4));
      this.sentPackets = 0;
    }
    get finished() {
      return ["fertig", "fehler", "abgebrochen"].includes(this.state);
    }
    _wait(s) {
      this.tWait = this.eng.now() + s + this.timeoutS + Math.random() * 1.5;
    }
    start() {
      if (this.probe) this._sendProbe();
      else this._beginData(this.mode, "eingestellte Einstellung");
    }
    cancel() {
      if (!this.finished) {
        this.state = "abgebrochen";
        this.eng.log("Live-Senden abgebrochen.");
      }
    }
    _sendProbe() {
      const e = this.eng;
      this.probes++;
      const sig = ofdmTestTx(e.fs, e.leadS, { typ: "ruf", sid: this.sid, probe: PROBE_TIDS }, PROBE_TIDS, e.levelDb);
      e.send(sig, "Auto-Rate: Ruf + Probe");
      this.state = "probe";
      this._wait(sig.length / e.fs);
      e.log("Auto-Rate: Probe gesendet, warte auf den Bericht der Gegenstelle …");
    }
    _beginData(mode, why) {
      const e = this.eng, [pid, b, ri] = mode, spitze = mode[3] || "leistung";
      this.sess = new OutSession(this.payload, this.itype, pid, b, ri, this.frameS, spitze);
      this.state = "daten";
      e.log(`Sende ${ITYPE_NAMES[this.itype] || "Daten"} (${this.payload.length} Byte, ${this.sess.K} Pakete) mit P${pid}, ${b} Bit/Symbol, Rate-Index ${ri} (${why}).`);
      this._sendData(this.sess.firstBatch(this.extraPct), "Daten");
    }
    _announce(n, dauer) {
      const e = this.eng;
      return ctrlSignal({ typ: "daten", sid: hex(this.sess.sid), n, dauer: Math.round(dauer * 100) / 100, K: this.sess.K }, e.fs, e.leadS, e.levelDb);
    }
    _sendData(esis, label) {
      const e = this.eng, annS = this._announce(esis.length, 9999.99).length / e.fs;
      const sigs = this.sess.signals(esis, e.fs, e.leadS, e.levelDb, this.maxWavS, 0, annS);
      const dauer = sigs.reduce((s, x) => s + x.length, 0) / e.fs + 1 * (sigs.length - 1);
      const ann = this._announce(esis.length, dauer);
      sigs.forEach((s, i) => e.send(i === 0 ? concat2([ann, s]) : s, `${label} (${esis.length} Pakete)` + (sigs.length > 1 ? `, Teil ${i + 1} von ${sigs.length}` : "")));
      this.sentPackets += esis.length;
      if (this.confirm) this._wait(ann.length / e.fs + dauer);
      else {
        this.state = "fertig";
        e.log("Gesendet (ohne Bestätigung).");
      }
    }
    _later(fn, tEnd) {
      this.todo = [fn, tEnd + this.eng.guardS];
    }
    onCtrl(obj, tEnd) {
      const e = this.eng;
      if (this.state === "probe" && obj.typ === "bericht" && obj.sid === this.sid) {
        const rec = reportRec(obj);
        this.state = "start";
        if (!rec) {
          e.log("Auto-Rate: keine Einstellung sicher – versuche die robusteste (P0, QPSK 1/2).");
          this._later(() => this._beginData(ROBUST_MODE, "robusteste Einstellung"), tEnd);
        } else {
          e.log(`Auto-Rate: Bericht erhalten – ${rec.kbps.toFixed(1)} kbit/s mit ${rec.reserve.toFixed(1)} dB Reserve möglich.`);
          const mode = [rec.pid, rec.b, rec.ri, rec.spitze];
          this._later(() => this._beginData(mode, `Empfehlung der Gegenstelle, ${rec.kbps.toFixed(1)} kbit/s`), tEnd);
        }
      } else if ((this.state === "daten" || this.state === "sammeln") && this.sess && obj.sid === hex(this.sess.sid)) {
        if (obj.typ === "ok") {
          (this.oks = this.oks || /* @__PURE__ */ new Set()).add(String(obj.von || "?").slice(0, 8));
          if (this.state === "daten") {
            this.state = "sammeln";
            this.todo = null;
            this.tWait = tEnd + e.guardS + 3;
            e.log(`Gegenstelle bestätigt: vollständig empfangen (${this.sentPackets} Pakete gesendet, nötig ${this.sess.K}).`);
          } else this.tWait = Math.max(this.tWait || 0, tEnd + e.guardS + 2);
        } else if (obj.typ === "nachschub" && this.state === "sammeln" && !this.todo) {
          const f = obj.fehlen;
          this.state = "daten";
          this._later(() => this._more(f), tEnd);
        } else if (obj.typ === "nachschub" && !this.todo) {
          const f = obj.fehlen;
          this._later(() => this._more(f), tEnd);
        }
      }
    }
    _more(fehlen) {
      const e = this.eng;
      this.rounds++;
      if (this.rounds > this.maxRounds) {
        this.state = "fehler";
        e.log("Zu viele Runden ohne Bestätigung – abgebrochen.");
        return;
      }
      const ok = Number.isInteger(fehlen) && fehlen > 0 && fehlen <= this.sess.K;
      let n = ok ? fehlen : Math.max(1, Math.ceil(this.sess.K * 0.25));
      n += Math.max(1, Math.floor(n / 4));
      e.log(`Nachschub: sende ${n} weitere Pakete (Runde ${this.rounds} von ${this.maxRounds}).`);
      this._sendData(this.sess.more(n), `Nachschub, Runde ${this.rounds}`);
    }
    tick(t) {
      if (this.finished) return;
      if (this.todo) {
        const [fn, nb] = this.todo;
        if (t >= nb && !this.eng.channelBusy()) {
          this.todo = null;
          fn();
        }
        return;
      }
      if (this.tWait === null || t < this.tWait || this.eng.channelBusy()) return;
      if (this.state === "sammeln") {
        this.state = "fertig";
        const n = this.oks ? this.oks.size : 0;
        if (n > 1) this.eng.log(`${n} Empfänger haben bestätigt (${[...this.oks].sort().join(", ")}).`);
        return;
      }
      if (this.state === "probe") {
        if (this.probes >= 2) {
          if (this.mode) {
            this.eng.log("Auto-Rate: kein Bericht – sende mit der eingestellten Einstellung.");
            this._beginData(this.mode, "eingestellte Einstellung, kein Bericht");
          } else {
            this.state = "fehler";
            this.eng.log("Auto-Rate: keine Antwort der Gegenstelle – abgebrochen.");
          }
          return;
        }
        this.eng.log("Auto-Rate: keine Antwort – die Probe wird wiederholt.");
        this._sendProbe();
      } else if (this.state === "daten") {
        this.eng.log("Keine Bestätigung erhalten.");
        this._more(null);
      }
    }
  };

  // src/funk/presets.js
  var FUNK_LEITERN = {
    walkie: [[1, 1, 0], [0, 1, 1], [0, 2, 0], [0, 2, 2], [0, 4, 0], [0, 4, 2], [0, 6, 1], [0, 6, 2], [0, 8, 1], [0, 8, 2]],
    fm: [[0, 1, 1], [0, 2, 0], [2, 2, 0], [2, 2, 2], [2, 4, 0], [2, 4, 2], [2, 6, 1], [2, 6, 2], [2, 8, 1], [2, 8, 2]],
    am: [[1, 1, 0], [0, 1, 0], [0, 1, 2], [0, 2, 0], [0, 2, 1], [0, 2, 2], [0, 4, 0], [0, 4, 1], [0, 4, 2], [0, 6, 1]],
    chat: [[1, 1, 0], [0, 1, 0], [0, 1, 2], [0, 2, 0], [0, 2, 2], [2, 2, 0], [0, 4, 0], [2, 2, 2], [0, 4, 2], [2, 4, 0]]
  };
  var funkErlaubt = (art) => art in FUNK_LEITERN ? new Set(FUNK_LEITERN[art].map((m) => m.join(","))) : null;
  var funkProfile = (art) => art in FUNK_LEITERN ? [...new Set(FUNK_LEITERN[art].map((m) => m[0]))].sort() : [0, 1, 2];
  var kbpsText = (pid, b, ri) => `${(ofdmNetBps(pid, b, ri) / 1e3).toFixed(1).replace(".", ",")} kbit/s`;
  var modeText = (m) => `${OFDM_MOD_NAMES[m.b]} ${OFDM_RATE_NAMES[m.ri]} · P${m.pid} · ${kbpsText(m.pid, m.b, m.ri)}`;

  // src/funk/linkkeys.js
  var LINK_CTX = utf8("Tropfen3.5/Direktverbindung");
  var LINK_CTX2 = utf8("Tropfen3.6/Direktverbindung");
  var TAG_LEN = 16;
  var COMMIT_LEN = 32;
  var KEM_EK_LEN = 1184;
  var KEM_CT_LEN = 1088;
  var HAS_KEM = true;
  var tag16 = (key3, data) => hmac256(key3, data).slice(0, TAG_LEN);
  var ceq = (a, b) => {
    if (a.length !== b.length) return false;
    let d = 0;
    for (let i = 0; i < a.length; i++) d |= a[i] ^ b[i];
    return d === 0;
  };
  var fingerprintText = (fp8) => hex(fp8).toUpperCase().match(/.{4}/g).join("-");
  var LinkKeys = class {
    constructor(kr, isPublic = false) {
      const ikm = cat(kdfRoot("S1", kr.s1_master), kdfRoot("S2", kr.s2_master), s3Secret(kr.s3_master, parseExtra(kr.s3_zusatzschluessel || "")));
      this.root = hkdf512(ikm, LINK_CTX, cat(LINK_CTX, utf8("|root")), 64);
      this.kStatic = hkdf512(this.root, new Uint8Array(0), cat(LINK_CTX, utf8("|static")), 32);
      this.fingerprint = kr.fingerabdruck || "";
      this.fp = hkdf512(this.root, new Uint8Array(0), cat(LINK_CTX, utf8("|kennung")), 8);
      this.kennung = fingerprintText(this.fp);
      this.public = !!isPublic;
      this.name = kr.name || "";
    }
    tagStatic(d) {
      return tag16(this.kStatic, d);
    }
    checkStatic(d, t) {
      return ceq(tag16(this.kStatic, d), t);
    }
  };
  var sessionOkm = (ikm, tr) => hkdf512(ikm, tr, cat(LINK_CTX2, utf8("|session")), 192);
  var LinkSession = class {
    constructor(okm, initiator) {
      if (okm.length !== 192) throw new Error("Sitzungsschlüssel: falsche Länge");
      this.root = okm.slice(0, 64);
      const macA = okm.slice(64, 96), macB = okm.slice(96, 128), encA = okm.slice(128, 160), encB = okm.slice(160, 192);
      this.initiator = !!initiator;
      [this.macTx, this.macRx] = initiator ? [macA, macB] : [macB, macA];
      [this.encTx, this.encRx] = initiator ? [encA, encB] : [encB, encA];
    }
    tag(d) {
      return tag16(this.macTx, d);
    }
    check(d, t) {
      return ceq(tag16(this.macRx, d), t);
    }
    seal(p, aad, nonce) {
      return xcEnc(p, aad, nonce, this.encTx);
    }
    open(c, aad, nonce) {
      const r = xcDec(c, aad, nonce, this.encRx);
      if (!r) {
        const e = new Error("Authentifizierung fehlgeschlagen");
        e.crypto = true;
        throw e;
      }
      return r;
    }
  };
  var u32be3 = (v) => Uint8Array.of(v >>> 24, v >>> 16 & 255, v >>> 8 & 255, v & 255);
  var transcript = (...parts) => sha256(cat(LINK_CTX2, utf8("|transkript"), ...parts.flatMap((p) => [u32be3(p.length), p])));
  var commitHash = (nb, xpubB, ekB) => sha256(cat(LINK_CTX2, utf8("|festlegung"), nb, xpubB, ekB));
  function sasCode(root, na, nb) {
    const b = hkdf512(root, cat(na, nb), cat(LINK_CTX2, utf8("|vergleichscode")), 8);
    let v = 0n;
    for (const x of b) v = v << 8n | BigInt(x);
    const s = String(v % 1000000n).padStart(6, "0");
    return s.slice(0, 3) + " " + s.slice(3);
  }
  var GEN = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789";
  function secretText(seed, groups) {
    let v = 0n;
    for (const x of seed) v = v << 8n | BigInt(x);
    const n = BigInt(GEN.length), out = [];
    for (let i = 0; i < groups * 5; i++) {
      out.push(GEN[Number(v % n)]);
      v /= n;
    }
    const g = [];
    for (let i = 0; i < out.length; i += 5) g.push(out.slice(i, i + 5).join(""));
    return g.join("-");
  }
  function exchangedBundle(root, na, nb) {
    const okm = hkdf512(root, cat(na, nb), cat(LINK_CTX2, utf8("|schluesselbund")), 256);
    return [6, 6, 9, 9].map((g, i) => secretText(okm.slice(i * 64, (i + 1) * 64), g));
  }
  var P = (1n << 255n) - 19n;
  var A24 = 121665n;
  var md = (a) => {
    const r = a % P;
    return r < 0n ? r + P : r;
  };
  function powmod(b, e) {
    let r = 1n;
    b = md(b);
    while (e > 0n) {
      if (e & 1n) r = r * b % P;
      b = b * b % P;
      e >>= 1n;
    }
    return r;
  }
  var le2big = (b) => {
    let v = 0n;
    for (let i = b.length - 1; i >= 0; i--) v = v << 8n | BigInt(b[i]);
    return v;
  };
  var big2le = (v, n = 32) => {
    const o = new Uint8Array(n);
    for (let i = 0; i < n; i++) {
      o[i] = Number(v & 255n);
      v >>= 8n;
    }
    return o;
  };
  function x25519(k, u) {
    const kb = Uint8Array.from(k);
    kb[0] &= 248;
    kb[31] &= 127;
    kb[31] |= 64;
    const ks = le2big(kb), ub = Uint8Array.from(u);
    ub[31] &= 127;
    const x1 = md(le2big(ub));
    let x2 = 1n, z2 = 0n, x3 = x1, z3 = 1n, swap = 0n;
    for (let t = 254n; t >= 0n; t--) {
      const kt = ks >> t & 1n;
      swap ^= kt;
      if (swap) {
        [x2, x3] = [x3, x2];
        [z2, z3] = [z3, z2];
      }
      swap = kt;
      const A = md(x2 + z2), AA = A * A % P, B = md(x2 - z2), BB = B * B % P, E = md(AA - BB), C = md(x3 + z3), D = md(x3 - z3);
      const DA = D * A % P, CB = C * B % P;
      x3 = md((DA + CB) ** 2n);
      z3 = md(x1 * md((DA - CB) ** 2n));
      x2 = AA * BB % P;
      z2 = E * md(AA + A24 * E) % P;
    }
    if (swap) {
      [x2, x3] = [x3, x2];
      [z2, z3] = [z3, z2];
    }
    return big2le(x2 * powmod(z2, P - 2n) % P);
  }
  var BASE = (() => {
    const b = new Uint8Array(32);
    b[0] = 9;
    return b;
  })();
  function x25519New() {
    const sk = randomBytes(32);
    return [sk, x25519(sk, BASE)];
  }
  function x25519Shared(sk, pub) {
    if (pub.length !== 32) throw new Error("X25519: falsche Länge");
    const s = x25519(sk, pub);
    if (!s.some((v) => v)) throw new Error("X25519: ungültiger öffentlicher Schlüssel");
    return s;
  }
  var Q = 3329;
  var PAR = { 768: { K: 3, DU: 10, DV: 4 }, 1024: { K: 4, DU: 11, DV: 5 } };
  var KEM1024_EK_LEN = 1568;
  var KEM1024_CT_LEN = 1568;
  var kemLevel = (n) => n === KEM_EK_LEN ? 768 : n === KEM1024_EK_LEN ? 1024 : null;
  var brv7 = (i) => parseInt(i.toString(2).padStart(7, "0").split("").reverse().join(""), 2);
  var pw = (b, e) => {
    let r = 1;
    b %= Q;
    while (e > 0) {
      if (e & 1) r = r * b % Q;
      b = b * b % Q;
      e >>= 1;
    }
    return r;
  };
  var ZETAS = Array.from({ length: 128 }, (_, i) => pw(17, brv7(i)));
  var GAMMAS = Array.from({ length: 128 }, (_, i) => pw(17, 2 * brv7(i) + 1));
  var NINV = 3303;
  var mq = (x) => (x % Q + Q) % Q;
  function ntt(f) {
    f = f.slice();
    let i = 1;
    for (let ln = 128; ln >= 2; ln >>= 1) for (let st = 0; st < 256; st += 2 * ln) {
      const z = ZETAS[i++];
      for (let j = st; j < st + ln; j++) {
        const t = z * f[j + ln] % Q;
        f[j + ln] = mq(f[j] - t);
        f[j] = (f[j] + t) % Q;
      }
    }
    return f;
  }
  function intt(f) {
    f = f.slice();
    let i = 127;
    for (let ln = 2; ln <= 128; ln <<= 1) for (let st = 0; st < 256; st += 2 * ln) {
      const z = ZETAS[i--];
      for (let j = st; j < st + ln; j++) {
        const t = f[j];
        f[j] = (t + f[j + ln]) % Q;
        f[j + ln] = mq(z * mq(f[j + ln] - t));
      }
    }
    return f.map((x) => x * NINV % Q);
  }
  function pmul(f, g) {
    const h2 = new Array(256);
    for (let i = 0; i < 128; i++) {
      const a0 = f[2 * i], a1 = f[2 * i + 1], b0 = g[2 * i], b1 = g[2 * i + 1];
      h2[2 * i] = (a0 * b0 + a1 * b1 % Q * GAMMAS[i]) % Q;
      h2[2 * i + 1] = (a0 * b1 + a1 * b0) % Q;
    }
    return h2;
  }
  var padd = (f, g) => f.map((a, i) => (a + g[i]) % Q);
  var psub = (f, g) => f.map((a, i) => mq(a - g[i]));
  function enc(f, d) {
    const o = new Uint8Array(32 * d);
    let bit = 0;
    for (const x of f) {
      for (let j = 0; j < d; j++, bit++) if (x >> j & 1) o[bit >> 3] |= 1 << (bit & 7);
    }
    return o;
  }
  function dec(b, d) {
    const o = new Array(256);
    let bit = 0;
    for (let i = 0; i < 256; i++) {
      let v = 0;
      for (let j = 0; j < d; j++, bit++) v |= (b[bit >> 3] >> (bit & 7) & 1) << j;
      o[i] = d === 12 ? v % Q : v;
    }
    return o;
  }
  var compress = (f, d) => f.map((x) => Math.floor((x * 2 ** (d + 1) + Q) / (2 * Q)) & (1 << d) - 1);
  var decompress = (f, d) => f.map((y) => Math.floor((Q * y + (1 << d - 1)) / 2 ** d));
  function sampleNtt(seed) {
    for (let n = 504; ; n += 168) {
      const buf = shake128(seed, n), out = [];
      for (let p = 0; out.length < 256 && p + 3 <= buf.length; p += 3) {
        const d1 = buf[p] + 256 * (buf[p + 1] & 15), d2 = (buf[p + 1] >> 4) + 16 * buf[p + 2];
        if (d1 < Q) out.push(d1);
        if (d2 < Q && out.length < 256) out.push(d2);
      }
      if (out.length === 256) return out;
    }
  }
  function cbd(b) {
    const f = new Array(256);
    for (let i = 0; i < 256; i++) {
      let x = 0, y = 0;
      for (let j = 0; j < 2; j++) {
        const bx = 4 * i + j, by = 4 * i + 2 + j;
        x += b[bx >> 3] >> (bx & 7) & 1;
        y += b[by >> 3] >> (by & 7) & 1;
      }
      f[i] = mq(x - y);
    }
    return f;
  }
  var prf = (s, b) => shake256(cat(s, Uint8Array.of(b)), 128);
  var G = (c) => {
    const h2 = sha3_512(c);
    return [h2.slice(0, 32), h2.slice(32)];
  };
  var matrix = (rho, K) => Array.from({ length: K }, (_, i) => Array.from({ length: K }, (_2, j) => sampleNtt(cat(rho, Uint8Array.of(j, i)))));
  function pkeKeygen(d, lv = 768) {
    const { K } = PAR[lv], [rho, sigma] = G(cat(d, Uint8Array.of(K))), a = matrix(rho, K);
    let n = 0;
    const s = [], e = [];
    for (let i = 0; i < K; i++) s.push(cbd(prf(sigma, n++)));
    for (let i = 0; i < K; i++) e.push(cbd(prf(sigma, n++)));
    const sh = s.map(ntt), eh = e.map(ntt), th = [];
    for (let i = 0; i < K; i++) {
      let acc = eh[i];
      for (let j = 0; j < K; j++) acc = padd(acc, pmul(a[i][j], sh[j]));
      th.push(acc);
    }
    return [cat(...th.map((p) => enc(p, 12)), rho), cat(...sh.map((p) => enc(p, 12)))];
  }
  function pkeEncrypt(ek, m, r, lv = 768) {
    const { K, DU, DV } = PAR[lv];
    const th = Array.from({ length: K }, (_, i) => dec(ek.subarray(384 * i, 384 * (i + 1)), 12)), a = matrix(ek.subarray(384 * K, 384 * K + 32), K);
    let n = 0;
    const y = [], e1 = [];
    for (let i = 0; i < K; i++) y.push(cbd(prf(r, n++)));
    for (let i = 0; i < K; i++) e1.push(cbd(prf(r, n++)));
    const e2 = cbd(prf(r, n)), yh = y.map(ntt), u = [];
    for (let i = 0; i < K; i++) {
      let acc2 = new Array(256).fill(0);
      for (let j = 0; j < K; j++) acc2 = padd(acc2, pmul(a[j][i], yh[j]));
      u.push(padd(intt(acc2), e1[i]));
    }
    const mu = decompress(dec(m, 1), 1);
    let acc = new Array(256).fill(0);
    for (let j = 0; j < K; j++) acc = padd(acc, pmul(th[j], yh[j]));
    const v = padd(padd(intt(acc), e2), mu);
    return cat(...u.map((p) => enc(compress(p, DU), DU)), enc(compress(v, DV), DV));
  }
  function pkeDecrypt(dk, c, lv = 768) {
    const { K, DU, DV } = PAR[lv];
    const u = Array.from({ length: K }, (_, i) => decompress(dec(c.subarray(32 * DU * i, 32 * DU * (i + 1)), DU), DU));
    const v = decompress(dec(c.subarray(32 * DU * K, 32 * (DU * K + DV)), DV), DV);
    const sh = Array.from({ length: K }, (_, i) => dec(dk.subarray(384 * i, 384 * (i + 1)), 12));
    let acc = new Array(256).fill(0);
    for (let j = 0; j < K; j++) acc = padd(acc, pmul(sh[j], ntt(u[j])));
    return enc(compress(psub(v, intt(acc)), 1), 1);
  }
  function kemKeygenInternal(d, z, lv = 768) {
    const [ek, dkp] = pkeKeygen(d, lv);
    return [ek, cat(dkp, ek, sha3_256(ek), z)];
  }
  function kemNew(lv = 768) {
    const seed = randomBytes(64);
    const [ek, dk] = kemKeygenInternal(seed.slice(0, 32), seed.slice(32), lv);
    return [dk, ek];
  }
  function checkEk(ek) {
    const lv = kemLevel(ek.length);
    if (!lv) throw new Error("ML-KEM: falsche Schlüssellänge");
    for (let i = 0; i < PAR[lv].K; i++) {
      const blk = ek.subarray(384 * i, 384 * (i + 1));
      if (!ceq(enc(dec(blk, 12), 12), blk)) throw new Error("ML-KEM: ungültiger Schlüssel");
    }
    return lv;
  }
  function kemEncapsInternal(ek, m) {
    const lv = kemLevel(ek.length) || 768, [kk, r] = G(cat(m, sha3_256(ek)));
    return [kk, pkeEncrypt(ek, m, r, lv)];
  }
  function kemEncaps(ek) {
    checkEk(ek);
    return kemEncapsInternal(ek, randomBytes(32));
  }
  function kemDecaps(dk, c) {
    const lv = dk.length === 768 * 4 + 96 ? 1024 : 768, { K } = PAR[lv];
    if (c.length !== (lv === 1024 ? KEM1024_CT_LEN : KEM_CT_LEN)) throw new Error("ML-KEM: falsche Kapsellänge");
    const dkp = dk.subarray(0, 384 * K), ek = dk.subarray(384 * K, 768 * K + 32), h2 = dk.subarray(768 * K + 32, 768 * K + 64), z = dk.subarray(768 * K + 64);
    if (!ceq(sha3_256(ek), h2)) throw new Error("ML-KEM: privater Schlüssel beschädigt");
    const m2 = pkeDecrypt(dkp, c, lv), [k2, r2] = G(cat(m2, h2)), kbar = shake256(cat(z, c), 32), c2 = pkeEncrypt(ek, m2, r2, lv);
    return ceq(c, c2) ? k2 : kbar;
  }

  // src/funk/link.js
  var TROPFEN_VERSION = "3.9.2";
  var LINK_VERSION = 2;
  var K_CONNECT = 1;
  var K_ACCEPT = 2;
  var K_CONFIRM = 3;
  var K_DATA = 4;
  var K_ACK = 5;
  var K_BYE = 6;
  var K_REJECT = 7;
  var KIND_NAMES = { 1: "Ruf", 2: "Annahme", 3: "Bestätigung", 4: "Daten", 5: "Quittung", 6: "Trennen", 7: "Abgelehnt" };
  var FL_INIT = 1;
  var HEAD = 13;
  var SEG = 240;
  var DATA_HEAD = 20;
  var RUNS_PER_FRAME = 8;
  var MAX_ACK_RUNS = 200;
  var MAX_META = 4096;
  var F_LAST = 1;
  var F_FILE = 2;
  var F_COMP = 4;
  var ST_RUN = 0;
  var ST_DONE = 1;
  var ST_REJ = 2;
  var SPAN = Math.floor((8 << 20) / SEG);
  var MAX_INCOMING = 16;
  var CACHE_CHUNKS = 48;
  var PROFILE_PROBE = { 0: 0, 1: 3, 2: 6 };
  var LOW_PROBE = 2;
  var LINK_PROBE_TIDS = [0, 2, 3, 6];
  var ROBUST = { pid: 0, b: 2, ri: 0, spitze: "leistung", level_db: 0 };
  var CTRL_MODES = [ROBUST, { ...ROBUST, b: 1 }, { ...ROBUST, pid: 1, b: 1 }];
  var MARGIN_MIN = 2;
  var MARGIN_MAX = 6;
  var DUPLEX_WINDOW = 2;
  var LINK_CHUNK = 32 << 10;
  var MAX_LINK_BYTES = 256 * 2 ** 30;
  var MAX_LINK_TEXT = 16 << 20;
  var MAX_LINK_MEM = 64 << 20;
  var TD2 = new TextDecoder("utf-8", { fatal: true });
  var TDL = new TextDecoder("utf-8");
  var isInt = (v) => typeof v === "number" && Number.isInteger(v);
  var u16 = (v) => Uint8Array.of(v >> 8 & 255, v & 255);
  var u32 = (v) => Uint8Array.of(v >>> 24, v >>> 16 & 255, v >>> 8 & 255, v & 255);
  var u64 = (v) => {
    const b = new Uint8Array(8);
    new DataView(b.buffer).setBigUint64(0, BigInt(v));
    return b;
  };
  var concatF = (parts) => {
    let n = 0;
    for (const p of parts) n += p.length;
    const o = new Float64Array(n);
    let i = 0;
    for (const p of parts) {
      o.set(p, i);
      i += p.length;
    }
    return o;
  };
  function pack(kind, flags, linkId, seq, body, restS = 0, tagger = null) {
    const rest = Math.max(0, Math.min(65535, Math.ceil(restS * 10)));
    const p = cat(Uint8Array.of(84, 76, LINK_VERSION, kind, flags), linkId, u16(seq & 65535), u16(rest), body);
    return cat(p, tagger ? tagger(p) : new Uint8Array(TAG_LEN));
  }
  function unpack(p) {
    if (p.length < HEAD + TAG_LEN || p[0] !== 84 || p[1] !== 76 || p[2] !== LINK_VERSION || !(p[3] in KIND_NAMES) || p[4] & ~FL_INIT)
      throw new Error("kein Rahmen der Direktverbindung");
    return {
      kind: p[3],
      init: !!(p[4] & FL_INIT),
      link_id: p.slice(5, 9),
      seq: p[9] << 8 | p[10],
      rest_s: (p[11] << 8 | p[12]) / 10,
      body: p.slice(HEAD, p.length - TAG_LEN),
      signed: p.slice(0, p.length - TAG_LEN),
      tag: p.slice(p.length - TAG_LEN)
    };
  }
  var js = (obj) => import_pako2.default.deflate(utf8(JSON.stringify(obj)), { level: 9 });
  function unjs(b, limit = 64 << 10) {
    let obj;
    try {
      obj = JSON.parse(TD2.decode(inflateLimited(b, limit)));
    } catch {
      throw new Error("Inhalt unlesbar");
    }
    if (!obj || typeof obj !== "object" || Array.isArray(obj)) throw new Error("Inhalt unlesbar");
    return obj;
  }
  var safeJs = (b) => {
    try {
      return unjs(b);
    } catch {
      return {};
    }
  };
  function splitMeta(body, off) {
    if (body.length < off + 2) throw new Error("zu kurz");
    const n = body[off] << 8 | body[off + 1];
    if (body.length < off + 2 + n) throw new Error("zu kurz");
    return [unjs(body.slice(off + 2, off + 2 + n)), body.slice(off + 2 + n)];
  }
  var withMeta = (obj) => {
    const j = js(obj);
    return cat(u16(j.length), j);
  };
  function intv(v, lo = 0, hi = 2 ** 62) {
    if (!isInt(v) || v < lo || v > hi) throw new Error("keine gültige Zahl");
    return v;
  }
  var maxTotal = () => MAX_LINK_BYTES + MAX_META + 16 + 16 * (Math.floor(MAX_LINK_BYTES / LINK_CHUNK) + 2);
  function dataBody(tid, flags, total, metaLen, batch, runs, payload) {
    const h2 = new Uint8Array(DATA_HEAD), dv = new DataView(h2.buffer);
    dv.setUint32(0, tid);
    h2[4] = flags;
    dv.setBigUint64(5, BigInt(total));
    dv.setUint16(13, metaLen);
    dv.setUint32(15, batch >>> 0);
    h2[19] = runs.length;
    const r = new Uint8Array(6 * runs.length), rv = new DataView(r.buffer);
    runs.forEach(([s, c], i) => {
      rv.setUint32(6 * i, s);
      rv.setUint16(6 * i + 4, c);
    });
    return cat(h2, r, payload);
  }
  function parseData(body) {
    if (body.length < DATA_HEAD) throw new Error("Datenrahmen zu kurz");
    const dv = new DataView(body.buffer, body.byteOffset, body.byteLength);
    const tid = dv.getUint32(0), flags = body[4], total = Number(dv.getBigUint64(5)), mlen = dv.getUint16(13), batch = dv.getUint32(15), nr = body[19];
    if (flags & ~(F_LAST | F_FILE | F_COMP) || !(total > 0 && total <= maxTotal()) || !(mlen >= 2 && mlen <= MAX_META) || !(nr > 0 && nr <= RUNS_PER_FRAME) || body.length < DATA_HEAD + 6 * nr)
      throw new Error("Datenrahmen: ungültige Kopfdaten");
    const nseg = Math.ceil(total / SEG), runs = [];
    let pos = DATA_HEAD, prev = 0;
    for (let k = 0; k < nr; k++) {
      const s = dv.getUint32(pos), c = dv.getUint16(pos + 4);
      pos += 6;
      if (c === 0 || s < prev || s + c > nseg) throw new Error("Datenrahmen: Segmentnummern ungültig");
      runs.push([s, c]);
      prev = s + c;
    }
    const payload = body.slice(pos);
    let want = runs.reduce((a, [, c]) => a + c, 0) * SEG;
    const last = runs[runs.length - 1];
    if (last[0] + last[1] === nseg) want -= SEG - (total - (nseg - 1) * SEG);
    if (payload.length !== want) throw new Error("Datenrahmen: Länge passt nicht");
    return { tid, flags, total, meta_len: mlen, batch, runs, payload };
  }
  function toRuns(idx) {
    const runs = [];
    for (const i of [...idx].sort((a, b) => a - b)) {
      const r = runs[runs.length - 1];
      if (r && r[0] + r[1] === i) r[1]++;
      else runs.push([i, 1]);
    }
    return runs;
  }
  function inRuns(i, runs) {
    for (const [s, c] of runs) {
      if (i < s) return false;
      if (i < s + c) return true;
    }
    return false;
  }
  var modeKbps = (m) => ofdmNetBps(m.pid, m.b, m.ri) / 1e3;
  var ladder = () => OFDM_MODS.flatMap((b) => OFDM_RATES.map((_, ri) => [b, ri])).sort((x, y) => OFDM_REQ_SNR[x[0]][x[1]] - OFDM_REQ_SNR[y[0]][y[1]]);
  function stepDown(m, rungs, stufen = "frei") {
    const lad = FUNK_LEITERN[stufen];
    if (!lad) {
      const l1 = ladder();
      let i2 = l1.findIndex(([b3, ri3]) => b3 === m.b && ri3 === m.ri);
      if (i2 < 0) i2 = 0;
      const [b2, ri2] = l1[Math.max(0, i2 - rungs)];
      return { ...m, b: b2, ri: ri2 };
    }
    let i = lad.findIndex(([p3, b2, ri2]) => p3 === m.pid && b2 === m.b && ri2 === m.ri);
    if (i < 0) {
      const kb = modeKbps(m) * 1e3 + 1e-6;
      i = 0;
      lad.forEach((r, j) => {
        if (ofdmNetBps(...r) <= kb) i = j;
      });
    }
    const [p, b, ri] = lad[Math.max(0, i - rungs)];
    return { ...m, pid: p, b, ri };
  }
  function stufeNr(m, stufen) {
    const lad = FUNK_LEITERN[stufen];
    if (!lad) return null;
    const i = lad.findIndex(([p, b, ri]) => p === m.pid && b === m.b && ri === m.ri);
    return i < 0 ? null : i + 1;
  }
  function validMode(e) {
    if (!e || typeof e !== "object") return null;
    const num = (v) => typeof v === "number" ? v : typeof v === "string" && v.trim() !== "" ? Number(v) : NaN;
    const m = { pid: Math.trunc(num(e.pid)), b: Math.trunc(num(e.b)), ri: Math.trunc(num(e.ri)), level_db: e.level_db == null ? 0 : num(e.level_db), spitze: e.spitze === "sauber" ? "sauber" : "leistung" };
    if ([m.pid, m.b, m.ri, m.level_db].some((v) => !Number.isFinite(v))) return null;
    if (!(m.pid in OFDM_PROFILE_DEFS) || !OFDM_MODS.includes(m.b) || !(m.ri >= 0 && m.ri < OFDM_RATES.length) || !(m.level_db >= -40 && m.level_db <= 0)) return null;
    return m;
  }
  function parseFix(v) {
    if (v == null || v === "auto" || v === "") return null;
    if (!Array.isArray(v) || v.length !== 3) return null;
    const [p, b, ri] = v.map((x) => Math.trunc(+x));
    return validMode({ pid: p, b, ri }) ? [p, b, ri] : null;
  }
  function parseCr(v) {
    if (v == null || v === "auto" || v === "" || typeof v === "boolean") return null;
    const n = Math.trunc(+v);
    return Number.isFinite(n) && n >= 0 && n < OFDM_RATES.length ? n : null;
  }
  function withRate(m, ri) {
    if (!m || ri == null || m.ri === ri) return m;
    const need = OFDM_REQ_SNR[m.b][m.ri], ok = OFDM_MODS.filter((b) => OFDM_REQ_SNR[b][ri] <= need + 1e-9);
    return { ...m, b: ok.length ? Math.max(...ok) : Math.min(...OFDM_MODS), ri };
  }
  function probeTids(stufen) {
    if (!(stufen in FUNK_LEITERN)) return [...LINK_PROBE_TIDS];
    return [PROFILE_PROBE[0], LOW_PROBE, ...funkProfile(stufen).filter((p) => p !== 0).map((p) => PROFILE_PROBE[p])];
  }
  var Layout = class {
    constructor(total, metaLen) {
      if (!(metaLen >= 2 && metaLen <= MAX_META)) throw new Error("Datenstrom: Metadaten ungültig");
      const m0 = metaLen + 16;
      if (total < m0) throw new Error("Datenstrom: zu kurz");
      const rest = total - m0, step = LINK_CHUNK + 16, n = Math.ceil(rest / step);
      if (n && rest - (n - 1) * step < 17) throw new Error("Datenstrom: Länge ungültig");
      Object.assign(this, { total, metaLen, m0, step, ch: LINK_CHUNK });
      this.content = rest - 16 * n;
      if (this.content > MAX_LINK_BYTES) throw new Error("Datenstrom: zu groß");
      this.nchunks = n + 1;
      this.nseg = Math.ceil(total / SEG);
    }
    static totalFor(metaLen, content) {
      return metaLen + 16 + content + 16 * Math.ceil(content / LINK_CHUNK);
    }
    chunkSpan(c) {
      if (c === 0) return [0, this.m0];
      const a = this.m0 + (c - 1) * this.step;
      return [a, Math.min(a + this.step, this.total)];
    }
    chunkAt(pos) {
      return pos < this.m0 ? 0 : 1 + Math.floor((pos - this.m0) / this.step);
    }
    segSpan(i) {
      const a = i * SEG;
      return [a, Math.min(a + SEG, this.total)];
    }
  };
  var chunkNonce = (tid, c, fromInit) => cat(utf8("TLv2"), u32(tid), u64(c), Uint8Array.of(fromInit ? 1 : 2), new Uint8Array(7));
  var chunkAad = (linkId, tid, c, lay, fromInit) => cat(utf8("Tropfen3.6/Link|"), linkId, Uint8Array.of(fromInit ? 1 : 2), u32(tid), u64(c), u64(lay.total), u16(lay.metaLen), Uint8Array.of(c === lay.nchunks - 1 ? 1 : 0));
  function fileFid(name, size, data) {
    const h2 = sha256(cat(utf8(`Tropfen/fid|${name}|${size}|`), data.subarray(0, 65536), data.subarray(Math.max(0, data.length - 65536))));
    return hex(h2).slice(0, 32);
  }
  var MAX_PARKED = 128 << 20;
  var OutTransfer = class {
    constructor(tid, art, name, typ, size, meta, sess, linkId, fromInit, data, comp) {
      Object.assign(this, { tid, art, name, typ, size, comp, meta, sess, linkId, fromInit, data });
      this.lay = new Layout(Layout.totalFor(meta.length, data.length), meta.length);
      this.n = this.lay.nseg;
      this.nextNew = 0;
      this.retx = /* @__PURE__ */ new Set();
      this.inflight = /* @__PURE__ */ new Map();
      this.base = 0;
      this.have = 0;
      this.done = false;
      this.failed = null;
      this.cache = /* @__PURE__ */ new Map();
    }
    close() {
    }
    _plain(c) {
      if (c === 0) return this.meta;
      const [a, b] = this.lay.chunkSpan(c), off = (c - 1) * this.lay.ch;
      return this.data.subarray(off, off + b - a - 16);
    }
    sealed(c) {
      let ct = this.cache.get(c);
      if (ct) {
        this.cache.delete(c);
        this.cache.set(c, ct);
        return ct;
      }
      ct = this.sess.seal(this._plain(c), chunkAad(this.linkId, this.tid, c, this.lay, this.fromInit), chunkNonce(this.tid, c, this.fromInit));
      this.cache.set(c, ct);
      while (this.cache.size > CACHE_CHUNKS) this.cache.delete(this.cache.keys().next().value);
      return ct;
    }
    seg(i) {
      let [a, b] = this.lay.segSpan(i);
      const out = [];
      let c = this.lay.chunkAt(a);
      while (a < b) {
        const [ca, cb] = this.lay.chunkSpan(c), e = Math.min(b, cb);
        out.push(this.sealed(c).subarray(a - ca, e - ca));
        a = e;
        c++;
      }
      return cat(...out);
    }
    remaining() {
      return this.retx.size + (this.n - this.nextNew);
    }
    canSend() {
      return !this.done && (this.retx.size > 0 || this.nextNew < Math.min(this.n, this.base + SPAN));
    }
    take(k) {
      const out = [...this.retx].sort((a, b) => a - b).slice(0, k);
      for (const i of out) this.retx.delete(i);
      const lim = Math.min(this.n, this.base + SPAN);
      while (out.length < k && this.nextNew < lim) out.push(this.nextNew++);
      return out.sort((a, b) => a - b);
    }
    onAck(upto, runs, have, hi, batchLimit) {
      upto = Math.min(upto, this.n);
      this.base = Math.max(this.base, upto);
      this.have = Math.max(have, upto);
      if (upto > this.nextNew) this.nextNew = upto;
      for (const [i, b] of [...this.inflight]) {
        if (i < upto || inRuns(i, runs)) this.inflight.delete(i);
        else if (batchLimit == null || b <= batchLimit && i < hi) {
          this.inflight.delete(i);
          this.retx.add(i);
        }
      }
      if (this.retx.size) this.retx = new Set([...this.retx].filter((i) => !(i < upto || inRuns(i, runs))));
    }
    lost(batchLimit = null) {
      for (const [i, b] of [...this.inflight]) if (batchLimit == null || b <= batchLimit) {
        this.inflight.delete(i);
        this.retx.add(i);
      }
    }
  };
  var InTransfer = class {
    constructor(eng, tid, total, metaLen, flags) {
      this.lay = new Layout(total, metaLen);
      this.tid = tid;
      this.flags = flags;
      this.n = this.lay.nseg;
      this.upto = 0;
      this.got = /* @__PURE__ */ new Set();
      this.count = 0;
      this.cbuf = /* @__PURE__ */ new Map();
      this.cdone = new Uint8Array(this.lay.nchunks);
      this.ndone = 0;
      this.meta = null;
      this.state = ST_RUN;
      this.grund = "";
      this.mem = null;
      this.eng = eng;
      this.resumed = 0;
      const limit = flags & F_FILE ? MAX_LINK_MEM : MAX_LINK_TEXT;
      if (this.lay.content > limit) {
        this.fail("zu groß" + (flags & F_FILE ? " ohne Empfangsordner" : " für eine Nachricht"));
        return;
      }
      this.mem = new Uint8Array(this.lay.content);
    }
    fail(g) {
      this.state = ST_REJ;
      this.grund = g;
      this.cleanup();
    }
    cleanup(keep = false) {
      this.cbuf = /* @__PURE__ */ new Map();
      if (!keep || this.state !== ST_RUN || !this.meta || typeof this.meta.fid !== "string" || !this.mem || !this.eng) return;
      let k = 1;
      while (k < this.lay.nchunks && this.cdone[k]) k++;
      if (k <= 1) return;
      const P2 = this.eng.parked || (this.eng.parked = /* @__PURE__ */ new Map());
      P2.set(this.meta.fid, { total: this.lay.total, metaLen: this.lay.metaLen, k, mem: this.mem });
      let sum = 0;
      for (const v of P2.values()) sum += v.mem.length;
      while (sum > MAX_PARKED && P2.size > 1) {
        const [f, v] = P2.entries().next().value;
        P2.delete(f);
        sum -= v.mem.length;
      }
    }
    _tryResume() {
      const P2 = this.eng && this.eng.parked, fid = this.meta && this.meta.fid;
      if (!P2 || typeof fid !== "string" || !P2.has(fid)) return;
      const r = P2.get(fid);
      if (r.total !== this.lay.total || r.metaLen !== this.lay.metaLen) return;
      P2.delete(fid);
      this.mem = r.mem;
      for (let ch = 1; ch < r.k; ch++) {
        if (!this.cdone[ch]) {
          this.cdone[ch] = 1;
          this.ndone++;
        }
        this.cbuf.delete(ch);
      }
      const s0 = r.k < this.lay.nchunks ? Math.floor(this.lay.chunkSpan(r.k)[0] / SEG) : this.lay.nseg;
      if (s0 > this.upto) {
        let below = 0;
        for (const i of this.got) if (i < s0) below++;
        this.count += s0 - this.upto - below;
        this.got = new Set([...this.got].filter((i) => i >= s0));
        this.upto = s0;
        while (this.got.has(this.upto)) {
          this.got.delete(this.upto);
          this.upto++;
        }
      }
      this.resumed = (r.k - 1) * this.lay.ch;
    }
    get complete() {
      return this.state === ST_RUN && this.ndone === this.lay.nchunks;
    }
    report() {
      let runs = toRuns(this.got);
      if (runs.length > MAX_ACK_RUNS) {
        runs = runs.slice(0, MAX_ACK_RUNS);
        const l = runs[runs.length - 1];
        return [this.upto, runs, l[0] + l[1]];
      }
      return [this.upto, runs, this.n];
    }
    add(runs, payload, sess, linkId, peerInit) {
      let pos = 0;
      const touched = /* @__PURE__ */ new Set(), lay = this.lay;
      for (const [s, c] of runs) for (let i = s; i < s + c; i++) {
        const [a, b] = lay.segSpan(i), part = payload.subarray(pos, pos + b - a);
        pos += b - a;
        if (this.state !== ST_RUN || i < this.upto || this.got.has(i) || i >= this.upto + SPAN) continue;
        this.got.add(i);
        this.count++;
        for (let ch = lay.chunkAt(a); ch <= lay.chunkAt(b - 1); ch++) {
          if (this.cdone[ch]) continue;
          const [ca, cb] = lay.chunkSpan(ch);
          let buf = this.cbuf.get(ch);
          if (!buf) {
            buf = new Uint8Array(cb - ca);
            this.cbuf.set(ch, buf);
          }
          const oa = Math.max(a, ca), ob = Math.min(b, cb);
          buf.set(part.subarray(oa - a, ob - a), oa - ca);
          touched.add(ch);
        }
      }
      while (this.got.has(this.upto)) {
        this.got.delete(this.upto);
        this.upto++;
      }
      for (const ch of [...touched].sort((x, y) => x - y)) if (this.state === ST_RUN && !this.cdone[ch] && this._ready(ch)) this._finish(ch, sess, linkId, peerInit);
    }
    _ready(ch) {
      const [ca, cb] = this.lay.chunkSpan(ch);
      for (let j = Math.floor(ca / SEG); j <= Math.floor((cb - 1) / SEG); j++) if (!(j < this.upto || this.got.has(j))) return false;
      return true;
    }
    _finish(ch, sess, linkId, peerInit) {
      const ct = this.cbuf.get(ch);
      this.cbuf.delete(ch);
      let plain;
      try {
        plain = sess.open(ct, chunkAad(linkId, this.tid, ch, this.lay, peerInit), chunkNonce(this.tid, ch, peerInit));
      } catch {
        this.fail("Block ließ sich nicht entschlüsseln (beschädigt oder manipuliert)");
        return;
      }
      try {
        if (ch === 0) {
          this.meta = this._checkMeta(plain);
          this._tryResume();
        } else this.mem.set(plain, (ch - 1) * this.lay.ch);
      } catch (e) {
        this.fail(e.message);
        return;
      }
      this.cdone[ch] = 1;
      this.ndone++;
    }
    _checkMeta(plain) {
      let m;
      try {
        m = JSON.parse(TD2.decode(plain));
      } catch {
        throw new Error("Metadaten unlesbar");
      }
      let ok = m && typeof m === "object" && ["text", "datei"].includes(m.art) && typeof (m.name ?? "") === "string" && typeof (m.typ ?? "") === "string" && typeof (m.zlib ?? false) === "boolean";
      let size = -1;
      if (ok) {
        try {
          size = intv(m.groesse, 0, MAX_LINK_BYTES);
        } catch {
          ok = false;
        }
      }
      if (!ok) throw new Error("Metadaten unvollständig");
      if (m.art === "datei" !== !!(this.flags & F_FILE) || !!m.zlib !== !!(this.flags & F_COMP)) throw new Error("Metadaten passen nicht zum Datenstrom");
      if (!m.zlib && size !== this.lay.content) throw new Error("Größe passt nicht");
      if (m.zlib && size > MAX_LINK_MEM) throw new Error("entpackt zu groß");
      if (m.art === "text" && size > MAX_LINK_TEXT) throw new Error("Nachricht zu groß");
      return m;
    }
  };
  var LinkEngine = class extends LiveEngine {
    constructor(fs, keys, {
      leadS = 0.5,
      levelDb = 0,
      guardS = 1,
      batchS = 16,
      maxTxS = 0,
      frameS = 4.5,
      accept = true,
      kex = false,
      duplex = false,
      stufen = "frei",
      txFix = "auto",
      rxFix = "auto",
      txCr = "auto",
      rxCr = "auto"
    } = {}) {
      super(fs, leadS, levelDb, guardS);
      this.keys = keys;
      this.accept = accept;
      this.batchS = batchS;
      this.maxTxS = maxTxS;
      this.frameS = frameS;
      this.txFix = this.rxFix = null;
      this.txCr = this.rxCr = null;
      this.state = "frei";
      this.duplex = false;
      this.setOptions({ kex, duplex, stufen, txFix, rxFix, txCr, rxCr });
      this.state = "frei";
      this.seq = 0;
      this.nextTid = 1;
      this.connectTries = 0;
      this.tConnect = null;
      this.txEnd = 0;
      this.jitter = Math.random() * 0.4;
      this.later = [];
      this.warnedOld = false;
      this._resetLink();
    }
    _resetLink() {
      Object.assign(this, {
        linkId: null,
        sess: null,
        sessPre: null,
        nonceA: null,
        nonceB: null,
        initiator: false,
        modus: null,
        modeKex: false,
        kemUsed: false,
        kemLvl: 768,
        duplex: false,
        sessStufen: this.stufen,
        xPriv: null,
        xpubSelf: null,
        xpubPeer: null,
        dh: null,
        kemSk: null,
        ekSelf: new Uint8Array(0),
        ekPeer: new Uint8Array(0),
        confirmCt: new Uint8Array(0),
        na: null,
        nb: null,
        commit: null,
        sas: null,
        bund: null,
        connectSigned: null,
        th1: null,
        peerKennung: null,
        confirmBody: null,
        confirmPending: false,
        tConfirm: null,
        confirmTries: 0,
        txMode: { ...ROBUST },
        peerMode: null,
        out: [],
        inc: /* @__PURE__ */ new Map(),
        doneIn: /* @__PURE__ */ new Map(),
        aborted: [],
        oweAck: false,
        expectEnd: 0,
        lastRx: 0,
        waiting: false,
        tWait: null,
        retries: 0,
        batchOut: 0,
        ackedBatch: 0,
        batchEnds: /* @__PURE__ */ new Map(),
        peerBatch: 0,
        peerBatchEnds: /* @__PURE__ */ new Map(),
        meas: {},
        hist: {},
        peerSlopes: null,
        margin: MARGIN_MIN,
        rxOk: 0,
        rxFail: 0,
        handshake: null,
        lastSnr: null,
        testReq: false,
        peerTest: false,
        ctrlRobust: 0,
        okTurns: 0,
        lastDataBatch: 0,
        testSent: false,
        dxSaid: false
      });
    }
    setOptions({ kex, duplex, stufen, txFix, rxFix, txCr, rxCr } = {}) {
      if (kex != null) this.kex = !!kex;
      if (duplex != null) {
        const nw = !!duplex, changed = nw !== this.wantDuplex;
        this.wantDuplex = nw;
        if (changed && this.state === "verbunden") {
          if (!nw && this.duplex) this._setDuplex(false, "Vollduplex aus – ab jetzt wieder abwechselnd.");
          this.oweAck = true;
        }
      }
      if (stufen != null) this.stufen = stufen in FUNK_LEITERN ? stufen : "frei";
      if (txCr != null) this.txCr = parseCr(txCr);
      if (rxCr != null) {
        const n = parseCr(rxCr);
        if (n !== this.rxCr) {
          this.rxCr = n;
          if (this.state === "verbunden") this.oweAck = true;
        }
      }
      if (txFix != null) {
        this.txFix = parseFix(txFix);
        if (this.txFix && this.txMode) {
          const old = { ...this.txMode }, [p, b, ri] = this.txFix;
          this.txMode = { ...this.txMode, pid: p, b, ri };
          if ((old.pid !== p || old.b !== b || old.ri !== ri) && this.state === "verbunden")
            this.events.push(["link_tempo", { senden: { ...this.txMode }, kbps: modeKbps(this.txMode), vorher: old, stufe: stufeNr(this.txMode, this.sessStufen), hand: true }]);
        }
      }
      if (rxFix != null) {
        const n = parseFix(rxFix);
        if (JSON.stringify(n) !== JSON.stringify(this.rxFix)) {
          this.rxFix = n;
          if (this.state === "verbunden") this.oweAck = true;
        }
      }
    }
    _setDuplex(on, text) {
      this.duplex = on;
      this.waiting = false;
      this.retries = 0;
      this.ackedBatch = this.batchOut;
      for (const tr of this.out) tr.lost();
      this._say("verbunden", text);
    }
    requestTest() {
      if (this.state !== "verbunden") return false;
      this.testReq = true;
      this._say("verbunden", "Qualitätstest angefordert – meine Proben gehen mit der nächsten Sendung hinaus, die Gegenstelle antwortet mit ihren.");
      return true;
    }
    _ctrlMode() {
      return CTRL_MODES[Math.max(0, Math.min(CTRL_MODES.length - 1, this.ctrlRobust))];
    }
    _testProbes() {
      return funkProfile(this.sessStufen).map((p) => PROFILE_PROBE[p]);
    }
    setKeys(k) {
      this.keys = k;
    }
    _seq() {
      return ++this.seq;
    }
    _flags() {
      return this.initiator ? FL_INIT : 0;
    }
    _say(zustand, text) {
      this.events.push(["link", { zustand, text }]);
    }
    _setState(st, text) {
      this.state = st;
      this._say(st, text);
      if (st === "verbunden" && this.resend && this.resend.length) {
        const todo = this.resend;
        this.resend = [];
        for (const [name, typ, data, comp] of todo) {
          try {
            this._queue("datei", name, typ, data, comp);
            this._say(st, `Setze „${name}“ fort …`);
          } catch {
          }
        }
      }
    }
    send(signal2, what) {
      const t = this.now();
      this.txEnd = Math.max(t, this.txEnd) + signal2.length / this.fs + 0.3;
      super.send(signal2, what);
    }
    get connected() {
      return this.state === "verbunden";
    }
    get duplexActive() {
      return this.state === "verbunden" && this.duplex;
    }
    _allowed() {
      return funkErlaubt(this.sessStufen);
    }
    status() {
      return {
        zustand: this.state,
        senden: { ...this.txMode },
        kbps: modeKbps(this.txMode),
        empfangen: this.peerMode ? { ...this.peerMode } : null,
        reserve: this.margin,
        gegenstelle: this.peerKennung ? fingerprintText(this.peerKennung) : "",
        snr_db: this.lastSnr,
        modus: this.modus,
        duplex: this.duplex,
        stufen: this.sessStufen,
        sas: this.sas,
        pq: this.kemUsed,
        stufe: stufeNr(this.txMode, this.sessStufen),
        hand_senden: this.txFix != null,
        hand_empfangen: this.rxFix != null,
        test: this.testReq,
        steuer: this.ctrlRobust,
        laufend: this.out.map((t) => ({ tid: t.tid, name: t.name, art: t.art }))
      };
    }
    // ----- Befehle -----
    connect() {
      if (["verbunden", "verbindet", "antwortet"].includes(this.state)) return;
      this.later = this.later.filter((x) => !x[2].includes("trennen"));
      this._resetLink();
      this.linkId = randomBytes(4);
      this.nonceA = randomBytes(16);
      this.initiator = true;
      [this.xPriv, this.xpubSelf] = x25519New();
      this.connectTries++;
      const tids = probeTids(this.stufen);
      const meta = { v: TROPFEN_VERSION, p: LINK_VERSION, probe: tids, kex: this.kex, kem: HAS_KEM, kem1024: HAS_KEM, duplex: this.wantDuplex, stufen: this.stufen, pub: !!this.keys.public };
      const body = cat(this.nonceA, this.keys.fp, this.xpubSelf, js(meta));
      const probe = ofdmTestTx(this.fs, 0, null, tids, this.levelDb);
      const pkt = pack(K_CONNECT, FL_INIT, this.linkId, this._seq(), body, probe.length / this.fs, (d) => this.keys.tagStatic(d));
      this.connectSigned = pkt.slice(0, pkt.length - TAG_LEN);
      const sig = concatF([this._frames([pkt], ROBUST, this.leadS), probe]);
      this.send(sig, "Verbindungsruf + Probe");
      this._setState("ruft", `Rufe die Gegenstelle (Versuch ${this.connectTries}) …`);
      this.tConnect = this.now() + sig.length / this.fs + 18 + Math.random() * 2;
    }
    disconnect() {
      const bye = this.sess && ["verbunden", "verbindet", "antwortet"].includes(this.state);
      if (bye) {
        const pkt = pack(K_BYE, this._flags(), this.linkId, this._seq(), new Uint8Array(0), 0, (d) => this.sess.tag(d));
        const sig = this._frames([pkt], this._ctrlMode(), this.leadS);
        const t = this.now();
        let t0 = Math.max(this.expectEnd, this.lastRx) + this.guardS;
        if (this.duplexActive || !this.channelBusy() && t >= t0) {
          this.send(sig, "Verbindung trennen");
          t0 = t;
        } else this.later.push([Math.max(t, t0), sig, "Verbindung trennen"]);
        this.later.push([Math.max(t, t0) + 3 + Math.random() * 1.5, sig, "Verbindung trennen (Wiederholung)"]);
      }
      this._drop("Verbindung getrennt.");
      return !!bye;
    }
    _cleanupTransfers(keep = true) {
      this.resend = this.resend || [];
      if (keep) {
        for (const tr of this.out) if (!tr.done && tr.art === "datei") this.resend.push([tr.name, tr.typ, tr.comp ? import_pako2.default.inflate(tr.data) : tr.data, tr.comp]);
      }
      this.resend = this.resend.slice(-16);
      for (const tr of this.inc.values()) tr.cleanup(keep);
    }
    _drop(text) {
      const lost = this.out.filter((t) => !t.done), lostIn = [...this.inc.values()].filter((t) => t.state === ST_RUN);
      this._cleanupTransfers();
      this.out = [];
      this.inc = /* @__PURE__ */ new Map();
      this.oweAck = this.waiting = false;
      this.handshake = null;
      if (lost.length) text += ` ${lost.length} ausgehende Übertragung(en) nicht zugestellt.`;
      if (lostIn.length) text += ` ${lostIn.length} eingehende Übertragung(en) unvollständig – Fertiges bleibt aufgehoben, es geht beim nächsten Senden weiter.`;
      if (lost.length) text += " Nach dem Wiederverbinden sendet Tropfen sie automatisch weiter.";
      this._setState("getrennt", text);
      this.sess = this.sessPre = null;
      this.linkId = null;
      this.connectTries = 0;
      this.confirmPending = false;
    }
    sendText(text) {
      return this._queue("text", "", "", utf8(text), true);
    }
    sendFile(name, data, typ = "", compress2 = false) {
      return this._queue("datei", name, typ, data, compress2);
    }
    cancel(tid) {
      const tr = this.out.find((t) => t.tid === tid);
      if (!tr) return false;
      this.out = this.out.filter((t) => t !== tr);
      this.aborted.push(tid);
      if (this.aborted.length > 8) this.aborted.shift();
      this.oweAck = true;
      this.events.push(["link_abgebrochen", { tid, name: tr.name, art: tr.art, von: "ich" }]);
      return true;
    }
    _queue(art, name, typ, data, compress2) {
      if (this.state !== "verbunden" || !this.sess) throw new Error("Nicht verbunden – erst „Verbinden“.");
      const size = data.length;
      if (art === "text" && size > MAX_LINK_TEXT) throw new Error("Nachricht zu groß – als Datei senden.");
      if (art === "datei" && size > MAX_LINK_MEM) throw new Error("Datei zu groß für das Plugin (Grenze 64 MiB).");
      let comp = false;
      if (compress2 && size <= MAX_LINK_MEM / 4) {
        const packed = import_pako2.default.deflate(data, { level: 6 });
        if (packed.length < size - 16) {
          data = packed;
          comp = true;
        }
      }
      const nm = String(name).replace(/\\/g, "/").split("/").pop().slice(0, 200);
      const mo = { art, name: nm, groesse: size, typ: String(typ).slice(0, 120), zlib: comp };
      if (art === "datei" && !comp) mo.fid = fileFid(nm, size, data);
      const meta = utf8(JSON.stringify(mo));
      if (meta.length > MAX_META) throw new Error("Dateiname zu lang.");
      const tid = this.nextTid++;
      this.out.push(new OutTransfer(tid, art, nm, typ, size, meta, this.sess, this.linkId, this.initiator, data, comp));
      return tid;
    }
    // ----- Signale -----
    _frames(pkts, mode, leadS) {
      return ofdmTxFrames(pkts.map((p) => [p, PTYPE_LINK]), mode.pid, mode.b, mode.ri, this.fs, leadS, this._level(mode), null, mode.spitze || "leistung");
    }
    _level(mode) {
      return Math.max(-40, Math.min(0, this.levelDb + (mode.level_db || 0)));
    }
    _cap(m) {
      const [n, d] = OFDM_RATES[m.ri], k = Math.floor(LDPC_N * n / d);
      const perCw = ofdmFrameSeconds(m.pid, m.b, m.ri, Math.floor(k * 3 / 8)) - ofdmFrameSeconds(m.pid, m.b, m.ri, Math.floor(k * 2 / 8));
      const ncw = Math.max(1, Math.round(Math.max(this.frameS - 0.25, 0.5) / Math.max(perCw, 1e-3)));
      return Math.floor(ncw * k / 8) - 4 - HEAD - TAG_LEN - DATA_HEAD - 6 * RUNS_PER_FRAME;
    }
    _budget(fixedS) {
      let b = this.batchS * (this.duplex ? 0.75 : 1);
      if (this.maxTxS) b = Math.min(b, this.maxTxS - this.leadS - fixedS - 0.5);
      return Math.max(1, b);
    }
    // ----- Empfang -----
    _inLink() {
      return this.linkId != null && ["verbunden", "antwortet", "verbindet"].includes(this.state);
    }
    _handle(it) {
      const hdr = it.hdr || {};
      if ("error" in it && hdr.ptype === PTYPE_LINK) {
        if (this._inLink()) {
          this.rxFail++;
          this._peerActivity(it.t_end, 0, true);
          this.events.push(["link_rahmen", { ok: false, fehler: it.error }]);
        }
        return;
      }
      if ("test" in it && this._inLink()) {
        for (const [k, m] of Object.entries(it.test.frames)) {
          const tidx = +k;
          if (tidx < 0 || tidx >= TEST_PLAN.length) continue;
          this.meas[tidx] = [this.now(), m];
          (this.hist[tidx] = this.hist[tidx] || []).push(Math.min(m.snr_db, 35));
          this.hist[tidx] = this.hist[tidx].slice(-3);
        }
        this._peerActivity(it.t_end, 0, true);
        return;
      }
      if (!("error" in it) && !("test" in it) && it.ptype === PTYPE_LINK) {
        this._onLink(it);
        return;
      }
      super._handle(it);
    }
    _peerActivity(tEnd, restS, data) {
      this.lastRx = Math.max(this.lastRx, tEnd);
      this.expectEnd = Math.max(this.expectEnd, tEnd + restS);
      if (data && this.state === "verbunden") this.oweAck = true;
    }
    _onLink(it) {
      const p = it.payload;
      if (p[0] === 84 && p[1] === 76 && p[2] === 1) {
        if (!this.warnedOld) {
          this.warnedOld = true;
          this.events.push(["fehler", { error: "Rahmen einer Direktverbindung von Tropfen 3.5 empfangen – beide Seiten brauchen Tropfen 3.6." }]);
        }
        return;
      }
      let pk;
      try {
        pk = unpack(p);
      } catch {
        return;
      }
      const k = pk.kind;
      if (k === K_CONNECT) {
        this._onConnect(pk, it);
        return;
      }
      if (!this.linkId || hex(pk.link_id) !== hex(this.linkId)) return;
      if (pk.init === this.initiator) return;
      if (it.snr_db != null && Number.isFinite(+it.snr_db)) this.lastSnr = +it.snr_db;
      if (k === K_REJECT) {
        if (this.state === "ruft") this._onReject(pk);
        return;
      }
      if (k === K_ACCEPT) {
        this._onAccept(pk, it);
        return;
      }
      if (k === K_CONFIRM && !this.sess && this.sessPre) {
        if (!this._finalFromConfirm(pk)) return;
      }
      if (!this.sess) return;
      if (!this.sess.check(pk.signed, pk.tag)) {
        this.events.push(["fehler", { error: "Direktverbindung: Rahmen mit falscher Prüfsumme ignoriert." }]);
        return;
      }
      if (this.initiator && this.confirmPending && (k === K_DATA || k === K_ACK)) this.confirmPending = false;
      if (k === K_CONFIRM) {
        this._peerActivity(it.t_end, pk.rest_s, false);
        this._onConfirm(pk);
      } else if (k === K_DATA) {
        this.peerMode = { pid: it.pid, b: it.b, ri: it.ri, spitze: "leistung", level_db: 0 };
        if (this.state === "antwortet") {
          if (this.modeKex) return;
          this._setState("verbunden", this._connectedText());
        }
        this._onData(pk, it);
      } else if (k === K_ACK) {
        this._peerActivity(it.t_end, pk.rest_s, false);
        this._onAck(safeJs(pk.body));
      } else if (k === K_BYE) {
        if (["verbunden", "verbindet", "antwortet"].includes(this.state)) this._drop("Die Gegenstelle hat die Verbindung getrennt.");
      }
    }
    _connectedText() {
      if (this.modeKex) return `Verbunden ✓ – Schlüssel getauscht (${this.kemUsed ? `X25519 + ML-KEM-${this.kemLvl || 768}` : "X25519, ohne Post-Quanten-Schutz"}). Vergleichscode folgt – vorlesen und vergleichen!`;
      let txt = `Verbunden ✓ – gleicher Schlüsselbund (${this.keys.name || this.keys.fingerprint})`;
      if (this.keys.public) txt += " – ⚠ Standard-Schlüssel: jeder mit Tropfen kann sich verbinden";
      return txt + `. Ich sende mit ${modeText(this.txMode)}.`;
    }
    _onReject(pk) {
      const body = pk.body, fp = body.length >= 8 ? fingerprintText(body.slice(0, 8)) : "?", grund = safeJs(body.slice(8)).grund;
      let hint = { "kex-aus": " Dort ist „Schlüssel beim Verbinden tauschen“ aus.", "kex-gegenseite-aus": " Hier ist „Schlüssel beim Verbinden tauschen“ aus." }[grund] || "";
      if (!hint && !this.kex) hint = " Hier ist „Schlüssel beim Verbinden tauschen“ aus.";
      this._drop(`Abgelehnt: die Gegenstelle hat einen ANDEREN Schlüsselbund (ihre Kennung ${fp}, meine ${this.keys.kennung}).${hint} Entweder beide denselben Schlüsselbund wählen oder auf beiden Seiten den Schlüsseltausch erlauben.`);
    }
    _onConnect(pk, it) {
      const body = pk.body;
      if (!this.accept || body.length < 56 || !pk.init) return;
      if (this.state === "ruft" && hex(pk.link_id) >= hex(this.linkId || new Uint8Array(4).fill(255))) return;
      if (["verbunden", "verbindet", "antwortet"].includes(this.state) && this.linkId && hex(pk.link_id) === hex(this.linkId)) return;
      const nonceA = body.slice(0, 16), kennungA = body.slice(16, 24), xpubA = body.slice(24, 56), meta = safeJs(body.slice(56));
      const psk = this.keys.checkStatic(pk.signed, pk.tag), peerKex = meta.kex === true;
      let modus;
      if (psk && !(this.keys.public && this.kex && peerKex)) modus = "psk";
      else if (this.kex && peerKex) modus = "kex";
      else {
        const grund = peerKex ? "kex-aus" : this.kex ? "kex-gegenseite-aus" : "anderer";
        const sig = this._frames([pack(K_REJECT, 0, pk.link_id, this._seq(), cat(this.keys.fp, js({ grund })), 0, null)], ROBUST, this.leadS);
        this.later.push([it.t_end + pk.rest_s + this.guardS, sig, "Verbindung abgelehnt (anderer Schlüsselbund)"]);
        this._say(this.state, `Verbindungsversuch mit einem ANDEREN Schlüsselbund abgelehnt (Kennung der Gegenstelle ${fingerprintText(kennungA)}, meine ${this.keys.kennung}).` + (peerKex && !this.kex ? " Hier ist „Schlüssel beim Verbinden tauschen“ aus." : ""));
        return;
      }
      let xPriv, xpubB, dh;
      try {
        [xPriv, xpubB] = x25519New();
        dh = x25519Shared(xPriv, xpubA);
      } catch {
        return;
      }
      if (["verbunden", "verbindet", "antwortet"].includes(this.state)) this._cleanupTransfers();
      this.later = this.later.filter((x) => !x[2].includes("trennen"));
      this._resetLink();
      Object.assign(this, { linkId: pk.link_id, initiator: false, modus, nonceA, nonceB: randomBytes(16), xPriv, xpubSelf: xpubB, xpubPeer: xpubA, dh, connectSigned: pk.signed, peerKennung: kennungA });
      this.sessStufen = meta.stufen in FUNK_LEITERN ? meta.stufen : "frei";
      this.duplex = meta.duplex === true && this.wantDuplex;
      if (modus === "kex") {
        this.modeKex = true;
        if (meta.kem === true && HAS_KEM) {
          this.kemLvl = meta.kem1024 === true ? 1024 : 768;
          [this.kemSk, this.ekSelf] = kemNew(this.kemLvl);
        }
        this.nb = randomBytes(16);
        this.commit = commitHash(this.nb, this.xpubSelf, this.ekSelf);
      }
      const tids = (Array.isArray(meta.probe) ? meta.probe : []).filter((t) => isInt(t) && t >= 0 && t < TEST_PLAN.length).slice(0, TEST_PLAN.length);
      this.handshake = { art: "annahme", tids: new Set(tids), t_end: it.t_end, deadline: it.t_end + probeSeconds(tids) + 3 };
      this._setState("antwortet", "Verbindungsruf erkannt – " + (modus === "psk" ? "Schlüsselbund passt ✓" : "anderer Schlüsselbund: Schlüsseltausch") + ", messe die Strecke …");
    }
    _sendAccept(t) {
      const rep = this._report(true), tids = probeTids(this.sessStufen);
      const meta = { bericht: rep, probe: tids, modus: this.modus, duplex: this.duplex, stufen: this.sessStufen, kem: this.ekSelf.length > 0 };
      if (this.modeKex) meta.commit = hex(this.commit);
      const body = cat(this.nonceB, this.keys.fp, this.xpubSelf, withMeta(meta), this.ekSelf);
      const probe = ofdmTestTx(this.fs, 0, null, tids, this.levelDb);
      const full = pack(K_ACCEPT, 0, this.linkId, this._seq(), body, probe.length / this.fs, null), signed = full.slice(0, full.length - TAG_LEN);
      this.th1 = transcript(this.connectSigned, signed);
      const k1 = new LinkSession(sessionOkm(cat(this.modus === "psk" ? this.keys.root : new Uint8Array(0), this.dh), this.th1), false);
      if (this.modeKex && this.ekSelf.length) this.sessPre = k1;
      else this.sess = k1;
      const sig = concatF([this._frames([cat(signed, k1.tag(signed))], ROBUST, this.leadS), probe]);
      this.send(sig, "Verbindung annehmen + Probe");
      this.tWait = t + sig.length / this.fs + 40;
      this._say("antwortet", "Angenommen – warte auf die Bestätigung …");
    }
    _onAccept(pk, it) {
      const body = pk.body;
      if (this.state !== "ruft" || body.length < 58) return;
      const nonceB = body.slice(0, 16), kennungB = body.slice(16, 24), xpubB = body.slice(24, 56);
      let meta, ekB, dh;
      try {
        [meta, ekB] = splitMeta(body, 56);
        dh = x25519Shared(this.xPriv, xpubB);
      } catch {
        return;
      }
      const modus = meta.modus;
      if (!["psk", "kex"].includes(modus) || modus === "kex" && !this.kex) return;
      if (ekB.length && (!kemLevel(ekB.length) || !HAS_KEM)) return;
      if (ekB.length) this.kemLvl = kemLevel(ekB.length);
      const th1 = transcript(this.connectSigned, pk.signed);
      const k1 = new LinkSession(sessionOkm(cat(modus === "psk" ? this.keys.root : new Uint8Array(0), dh), th1), true);
      if (!k1.check(pk.signed, pk.tag)) return;
      let sess = k1, ct = new Uint8Array(0);
      if (modus === "kex") {
        let commit;
        try {
          commit = unhex(String(meta.commit ?? ""));
          if (!/^([0-9a-fA-F]{2})*$/.test(String(meta.commit ?? ""))) throw 0;
        } catch {
          return;
        }
        if (commit.length !== COMMIT_LEN) return;
        if (ekB.length) {
          let ss;
          try {
            [ss, ct] = kemEncaps(ekB);
          } catch {
            return;
          }
          sess = new LinkSession(sessionOkm(cat(k1.root, ss), transcript(th1, ct)), true);
        }
        this.modeKex = true;
        this.kemUsed = ekB.length > 0;
        this.commit = commit;
        this.na = randomBytes(16);
      }
      Object.assign(this, { sess, nonceB, peerKennung: kennungB, modus, xpubPeer: xpubB, ekPeer: ekB, confirmCt: ct });
      this.duplex = meta.duplex === true && this.wantDuplex;
      this.sessStufen = this.stufen;
      this._adopt(meta.bericht);
      const tids = (Array.isArray(meta.probe) ? meta.probe : []).filter((t) => isInt(t) && t >= 0 && t < TEST_PLAN.length);
      this.meas = {};
      this.hist = {};
      this.handshake = { art: "bestaetigung", tids: new Set(tids), t_end: it.t_end, deadline: it.t_end + probeSeconds(tids) + 3 };
      this._setState("verbindet", "Gegenstelle hat angenommen ✓ – " + (modus === "kex" ? "Schlüsseltausch, " : "") + "messe die Rückrichtung …");
    }
    _finalFromConfirm(pk) {
      let ct, ss;
      try {
        [, ct] = splitMeta(pk.body, 0);
        ss = kemDecaps(this.kemSk, ct);
      } catch {
        return false;
      }
      const sess = new LinkSession(sessionOkm(cat(this.sessPre.root, ss), transcript(this.th1, ct)), false);
      if (!sess.check(pk.signed, pk.tag)) return false;
      this.sess = sess;
      this.kemUsed = true;
      return true;
    }
    _onConfirm(pk) {
      if (this.state === "verbunden") {
        this.oweAck = true;
        return;
      }
      if (this.state !== "antwortet") return;
      let meta;
      try {
        [meta] = splitMeta(pk.body, 0);
      } catch {
        return;
      }
      if (this.modeKex) {
        const s = String(meta.na ?? ""), na = /^[0-9a-fA-F]{32}$/.test(s) ? unhex(s) : new Uint8Array(0);
        if (na.length !== 16) {
          this._drop("Schlüsseltausch: die Bestätigung ist unvollständig.");
          return;
        }
        this.na = na;
      }
      this._adopt(meta.bericht);
      this._setState("verbunden", this._connectedText());
      this.oweAck = true;
      if (this.modeKex) this._makeSas();
    }
    _makeSas() {
      this.sas = sasCode(this.sess.root, this.na, this.nb);
      this.bund = exchangedBundle(this.sess.root, this.na, this.nb);
      this.events.push(["link_sas", { code: this.sas, pq: this.kemUsed, kem: this.kemLvl || 768, bund: this.bund, kennung: fingerprintText(this.peerKennung || new Uint8Array(8)) }]);
    }
    _onData(pk, it) {
      let d;
      try {
        d = parseData(pk.body);
      } catch (e) {
        this.events.push(["fehler", { error: "Direktverbindung: " + e.message }]);
        return;
      }
      this.rxOk++;
      this._peerActivity(it.t_end, pk.rest_s, true);
      const b = d.batch;
      if (b > this.lastDataBatch) {
        this.lastDataBatch = b;
        this.okTurns++;
        if (this.okTurns >= 3 && this.ctrlRobust > 0) {
          this.ctrlRobust--;
          this.okTurns = 0;
        }
      }
      if (b > this.peerBatch) {
        this.peerBatchEnds.set(b, Math.max(this.peerBatchEnds.get(b) || 0, it.t_end + pk.rest_s));
        if (this.peerBatchEnds.size > 64) this.peerBatchEnds.delete(Math.min(...this.peerBatchEnds.keys()));
      }
      if (this.doneIn.has(d.tid)) return;
      let tr = this.inc.get(d.tid);
      if (!tr) {
        if (this.inc.size >= MAX_INCOMING) return;
        try {
          tr = new InTransfer(this, d.tid, d.total, d.meta_len, d.flags);
        } catch (e) {
          this.events.push(["fehler", { error: "Direktverbindung: " + e.message }]);
          return;
        }
        this.inc.set(d.tid, tr);
      } else if (tr.lay.total !== d.total || tr.lay.metaLen !== d.meta_len || (tr.flags & ~F_LAST) !== (d.flags & ~F_LAST)) return;
      if (tr.state === ST_RUN) tr.add(d.runs, d.payload, this.sess, this.linkId, !this.initiator);
      if (tr.state === ST_REJ) {
        this._finishIn(tr, ST_REJ);
        return;
      }
      const m = tr.meta || {};
      this.events.push(["link_fortschritt", { richtung: "ein", tid: tr.tid, fertig: tr.count, gesamt: tr.n, datei: !!(d.flags & F_FILE), name: String(m.name || "").slice(0, 200), groesse: tr.lay.content }]);
      if (tr.complete) this._deliver(tr);
    }
    _finishIn(tr, st) {
      this.inc.delete(tr.tid);
      this.doneIn.set(tr.tid, [st, tr.grund]);
      while (this.doneIn.size > 32) this.doneIn.delete(this.doneIn.keys().next().value);
      if (st === ST_REJ) {
        const name = (tr.meta || {}).name || (tr.flags & F_FILE ? "Datei" : "Nachricht");
        this.events.push(["fehler", { error: `Empfang von „${String(name).slice(0, 80)}“ abgebrochen: ${tr.grund}.` }]);
      }
    }
    _deliver(tr) {
      const m = tr.meta;
      let content;
      try {
        content = tr.mem;
        if (m.zlib) {
          content = import_pako2.default.inflate(content);
          if (content.length > MAX_LINK_MEM) throw new Error("entpackt zu groß");
        }
        if (content.length !== m.groesse) throw new Error("Größe passt nicht");
      } catch (e) {
        tr.fail(`nicht gespeichert (${e.message})`);
        this._finishIn(tr, ST_REJ);
        return;
      }
      this._finishIn(tr, ST_DONE);
      if (m.art === "text") {
        this.events.push(["link_text", { text: TDL.decode(content), tid: tr.tid }]);
        return;
      }
      this.events.push(["link_datei", { data: content, name: String(m.name || "datei.bin").slice(0, 200), typ: String(m.typ || "").slice(0, 120), groesse: m.groesse, tid: tr.tid }]);
    }
    _onAck(obj) {
      const batch = obj.batch;
      let lim = null;
      if (this.duplex) {
        lim = isInt(batch) && batch >= 0 && batch <= this.batchOut ? batch : 0;
        if (lim > this.ackedBatch) {
          this.ackedBatch = lim;
          this.retries = 0;
        }
      }
      const seen = /* @__PURE__ */ new Set();
      for (const entry of Array.isArray(obj.acks) ? obj.acks.slice(0, 64) : []) {
        let tid, upto, runs, have, st, hi, rr;
        try {
          if (!Array.isArray(entry)) throw 0;
          tid = intv(entry[0], 0, 2 ** 32);
          upto = intv(entry[1]);
          runs = entry[2];
          have = intv(entry[3]);
          st = intv(entry[4], 0, 2);
          hi = entry.length > 5 ? intv(entry[5]) : 2 ** 62;
          if (!Array.isArray(runs)) throw 0;
          rr = [];
          for (const r of runs.slice(0, MAX_ACK_RUNS)) {
            const s = intv(r[0]), c = intv(r[1], 1);
            if (rr.length && s < rr[rr.length - 1][0] + rr[rr.length - 1][1]) throw 0;
            rr.push([s, c]);
          }
        } catch {
          continue;
        }
        const tr = this.out.find((t) => t.tid === tid);
        if (!tr) continue;
        seen.add(tid);
        if (st === ST_DONE) tr.done = true;
        else if (st === ST_REJ) {
          const grund = entry.length > 6 ? String(entry[6]).slice(0, 200) : "abgelehnt";
          tr.failed = grund;
          tr.done = true;
          this.events.push(["fehler", { error: `Die Gegenstelle hat „${tr.name || "die Nachricht"}“ nicht angenommen: ${grund}.` }]);
        } else tr.onAck(upto, rr, have, hi, lim);
      }
      for (const tr of this.out) {
        if (!seen.has(tr.tid) && !tr.done) tr.lost(lim);
        this.events.push(["link_fortschritt", { richtung: "aus", tid: tr.tid, fertig: tr.done ? tr.n : tr.have, gesamt: tr.n, name: tr.name, art: tr.art, groesse: tr.size }]);
        if (tr.done && tr.failed == null) this.events.push(["link_gesendet", { tid: tr.tid, art: tr.art, name: tr.name, groesse: tr.size }]);
      }
      this.out = this.out.filter((t) => !t.done);
      if (!this.duplex) {
        this.waiting = false;
        this.retries = 0;
      }
      const ab = obj.abbruch;
      for (const tid of Array.isArray(ab) ? ab.slice(0, 16) : []) {
        const tr = isInt(tid) ? this.inc.get(tid) : null;
        if (tr) {
          tr.fail("vom Absender abgebrochen");
          this._finishIn(tr, ST_REJ);
        }
      }
      if (obj.empf != null) {
        this._adopt(obj.empf);
        if (this.testSent) {
          this.testSent = false;
          const snr = {};
          for (const [k, v] of Object.entries(this.hist)) if (v.length && TEST_PLAN[+k] && TEST_PLAN[+k][1] === 0) snr[TEST_PLAN[+k][0]] = Math.round(v[v.length - 1] * 10) / 10;
          this.events.push(["link_test", { senden: { ...this.txMode }, kbps: modeKbps(this.txMode), stufe: stufeNr(this.txMode, this.sessStufen), empfangen_snr: snr, hand: this.txFix != null }]);
        }
      }
      if (obj.test === true && !this.peerTest) {
        this.peerTest = true;
        this.oweAck = true;
        this._say("verbunden", "Die Gegenstelle hat einen Qualitätstest angefordert – meine Proben gehen mit der Quittung zurück.");
      }
      const dx = obj.dx;
      if (typeof dx === "boolean") {
        const want = dx && this.wantDuplex;
        if (want !== this.duplex) this._setDuplex(want, want ? "Vollduplex an – beide senden und hören gleichzeitig." : "Vollduplex aus – ab jetzt wieder abwechselnd.");
        else if (this.wantDuplex && !dx && !this.dxSaid) {
          this.dxSaid = true;
          this._say("verbunden", "Vollduplex: bei der Gegenstelle ist es aus – es wird weiter abwechselnd gesendet.");
        }
      }
      const nack = obj.nack;
      if (isInt(nack) && nack > 0) {
        if (nack > this.ctrlRobust && this.ctrlRobust < CTRL_MODES.length - 1) this.ctrlRobust = Math.min(CTRL_MODES.length - 1, Math.max(this.ctrlRobust + 1, Math.min(nack, 2)));
        this.okTurns = 0;
      }
      if (this.modeKex && this.initiator && this.sas == null && "nb" in obj) {
        const s = String(obj.nb), nb = /^[0-9a-fA-F]{32}$/.test(s) ? unhex(s) : new Uint8Array(0);
        if (nb.length !== 16 || hex(commitHash(nb, this.xpubPeer, this.ekPeer)) !== hex(this.commit)) {
          this._drop("⚠ Schlüsseltausch: die Festlegung der Gegenstelle passt nicht – möglicher Angriff in der Mitte. Verbindung getrennt.");
          return;
        }
        this.nb = nb;
        this._makeSas();
      }
    }
    _adopt(e) {
      let m = e && typeof e === "object" ? validMode(e) : null;
      if (!m) return;
      if (this.txFix) {
        const [p, b, ri] = this.txFix;
        m = { ...m, pid: p, b, ri };
      } else if (this.txCr != null) m = withRate(m, this.txCr);
      const level = Math.max(-40, Math.min(0, (this.txMode.level_db || 0) + m.level_db)), old = { ...this.txMode };
      this.txMode = { ...m, level_db: level };
      if (old.pid !== m.pid || old.b !== m.b || old.ri !== m.ri || old.spitze !== m.spitze)
        this.events.push(["link_tempo", { senden: { ...this.txMode }, kbps: modeKbps(this.txMode), vorher: old, stufe: stufeNr(this.txMode, this.sessStufen) }]);
    }
    _fluct() {
      let f = 0;
      for (const v of Object.values(this.hist)) if (v.length >= 2) f = Math.max(f, v[v.length - 1] - Math.min(...v) - 0.5);
      return Math.min(4, Math.max(0, f));
    }
    _report(initial) {
      const t = this.now();
      if (initial) {
        if (Object.keys(this.meas).length) {
          const fr = {};
          for (const [k, [, m]] of Object.entries(this.meas)) fr[k] = m;
          this.peerSlopes = {};
          for (const pid of [0, 1, 2]) this.peerSlopes[pid] = noiseSlope({ frames: fr }, pid);
        }
      } else {
        if (this.rxFail) this.margin = Math.min(MARGIN_MAX, this.margin + 1.5);
        else if (this.rxOk) this.margin = Math.max(MARGIN_MIN, this.margin - 1);
      }
      const ts = Object.values(this.meas).map((x) => x[0]), newest = ts.length ? Math.max(...ts) : 0;
      const dropped = Object.values(this.hist).some((v) => v.length >= 2 && v[v.length - 1] < v[v.length - 2] - 3);
      const frames = {};
      for (const [k, [t0, m]] of Object.entries(this.meas)) if (t - t0 < 60 && (initial || m.level_db === 0) && (!dropped || t0 >= newest - 5)) frames[k] = m;
      let mode = null;
      if (Object.keys(frames).length) {
        const rec = ofdmRecommend({ frames, clipped: 0, fs: this.fs }, this.margin, this.peerSlopes, this._fluct(), this._allowed());
        const b = rec.best;
        if (b) mode = { pid: b.pid, b: b.b, ri: b.ri, spitze: b.spitze, level_db: b.level_db, kbps: Math.round(b.kbps * 100) / 100, reserve: Math.round(b.reserve * 10) / 10 };
      }
      if (!initial && this.rxFail && this.peerMode) {
        const down = stepDown(this.peerMode, this.rxOk ? 1 : 2, this.sessStufen);
        if (!mode || modeKbps(mode) > modeKbps(down)) mode = { ...down, level_db: 0 };
      }
      if (!mode && initial) mode = { ...ROBUST };
      if (!initial) {
        const keep = {};
        for (const [k, v] of Object.entries(this.meas)) if (TEST_PLAN[+k][1] === 0) keep[k] = v;
        this.meas = keep;
      }
      this.rxOk = this.rxFail = 0;
      if (this.rxFix) {
        const [p, b, ri] = this.rxFix;
        mode = { pid: p, b, ri, spitze: (mode || {}).spitze || "leistung", level_db: (mode || {}).level_db || 0, hand: true };
      } else if (this.rxCr != null && mode) mode = withRate(mode, this.rxCr);
      if (mode) mode.margin = Math.round(this.margin * 10) / 10;
      return mode;
    }
    // ----- Wer ist dran? -----
    step() {
      for (const it of this.rx.poll()) this._handle(it);
      const t = this.now();
      this._tick(t);
      if (this.sender) this.sender.tick(t);
      if (this.autoReply) this._responderTick(t);
      const out = this.events;
      this.events = [];
      return out;
    }
    _tick(t) {
      const busy = this.channelBusy() && !this.duplexActive;
      if (this.later.length && !busy) {
        const due = this.later.filter((x) => x[0] <= t);
        this.later = this.later.filter((x) => x[0] > t);
        for (const [, sig, what] of due) this.send(sig, what);
      }
      if (this.state === "ruft") {
        if (t > (this.tConnect || 0) && !busy) {
          if (this.connectTries >= 3) this._drop("Die Gegenstelle antwortet nicht (dort Live-Funk mit Empfang an? Lautstärke, Kabel, Discord-Einstellungen?).");
          else this.connect();
        }
        return;
      }
      const hs = this.handshake;
      if (hs) {
        const ready = [...hs.tids].every((k) => k in this.meas) && t >= this.lastRx + this.guardS || t > hs.deadline;
        if (ready && !busy && t >= hs.t_end + this.guardS) {
          this.handshake = null;
          if (hs.art === "annahme") this._sendAccept(t);
          else {
            const rep = this._report(true), cm = { bericht: rep };
            if (this.modeKex) cm.na = hex(this.na);
            this.confirmBody = cat(withMeta(cm), this.confirmCt);
            this.confirmPending = true;
            this.confirmTries = 0;
            const keep = {};
            for (const [k, v] of Object.entries(this.meas)) if (TEST_PLAN[+k][1] === 0) keep[k] = v;
            this.meas = keep;
            this._setState("verbunden", this._connectedText());
            this._turn(t, []);
          }
        }
        return;
      }
      if (this.state === "antwortet") {
        if (busy && this.tWait != null) this.tWait = Math.max(this.tWait, t + 3);
        else if (this.tWait != null && t > this.tWait) this._drop("Die Gegenstelle hat die Verbindung nicht bestätigt.");
        return;
      }
      if (this.state !== "verbunden") return;
      if (this.duplex) {
        this._tickDuplex(t);
        return;
      }
      if (busy) {
        if (this.waiting && this.tWait != null) this.tWait = Math.max(this.tWait, t + 3);
        if (this.confirmPending && this.tConfirm != null) this.tConfirm = Math.max(this.tConfirm, t + 3);
        return;
      }
      if (this.oweAck) {
        if (t >= Math.max(this.expectEnd, this.lastRx) + this.guardS) {
          if (this.waiting) this._requeue(1);
          this._turn(t, [[K_ACK, null]]);
        }
        return;
      }
      if (this.waiting) {
        if (this.tWait != null && t > this.tWait + this.jitter * 5 * (this.retries + 1)) {
          this.retries++;
          if (this.retries > 5) {
            this._drop("Verbindung verloren (keine Quittung mehr).");
            return;
          }
          this._requeue(this.retries === 1 ? 0 : this.retries === 2 ? 1 : 2);
          this.testReq = true;
          this._say("verbunden", `Keine Quittung – ${this.retries === 1 ? "wiederhole" : "sende robuster"} (${modeText(this.txMode)}) mit Qualitätstest, Versuch ${this.retries} von 5.`);
          this._turn(t, [[K_ACK, null]]);
        }
        return;
      }
      if (this.confirmPending && this.tConfirm != null && t > this.tConfirm) {
        this.confirmTries++;
        if (this.confirmTries > 4) {
          this._drop("Die Gegenstelle bestätigt die Verbindung nicht (keine Antwort mehr).");
          return;
        }
        this._turn(t, []);
        return;
      }
      if (this.testReq || this.peerTest) {
        if (t >= Math.max(this.lastRx, this.txEnd) + this.guardS + (this.initiator ? 0.1 : 0.8) + this.jitter) this._turn(t, [[K_ACK, null]]);
        return;
      }
      if (this.out.some((tr) => tr.canSend())) {
        const delay = this.guardS + (this.initiator ? 0.1 : 1.2) + this.jitter;
        if (t >= Math.max(this.lastRx, this.txEnd) + delay) this._turn(t, []);
      }
    }
    _tickDuplex(t) {
      if (t < this.txEnd - 0.3) return;
      if (this.batchOut > this.ackedBatch) {
        const endB = this.batchEnds.get(this.ackedBatch + 1);
        if (endB != null && t > endB + this.batchS + this.guardS + 12 + this.jitter * 4) {
          this.retries++;
          if (this.retries > 6) {
            this._drop("Verbindung verloren (keine Quittung mehr).");
            return;
          }
          for (const tr of this.out) tr.lost();
          this.ackedBatch = this.batchOut;
          this._stepTx(this.retries === 1 ? 0 : this.retries === 2 ? 1 : 2);
          this.testReq = true;
        }
      }
      const ackDue = this.oweAck && t >= this.expectEnd + 0.3, win2 = this.batchOut - this.ackedBatch < DUPLEX_WINDOW;
      const data = win2 && this.out.some((tr) => tr.canSend()), conf = this.confirmPending && this.tConfirm != null && t > this.tConfirm;
      if (conf) {
        this.confirmTries++;
        if (this.confirmTries > 4) {
          this._drop("Die Gegenstelle bestätigt die Verbindung nicht (keine Antwort mehr).");
          return;
        }
      }
      const test = this.testReq || this.peerTest;
      if (ackDue || data || conf || test) this._turn(t, ackDue || test ? [[K_ACK, null]] : [], win2);
    }
    _stepTx(rungs) {
      if (this.txFix || rungs <= 0) return;
      const old = { ...this.txMode };
      this.txMode = stepDown(this.txMode, rungs, this.sessStufen);
      if (this.txCr != null && this.txMode.ri !== this.txCr) {
        const c = withRate(this.txMode, this.txCr);
        if (modeKbps(c) < modeKbps(old)) this.txMode = c;
      }
      if (old.pid !== this.txMode.pid || old.b !== this.txMode.b || old.ri !== this.txMode.ri)
        this.events.push(["link_tempo", { senden: { ...this.txMode }, kbps: modeKbps(this.txMode), vorher: old, stufe: stufeNr(this.txMode, this.sessStufen) }]);
    }
    _requeue(rungs) {
      for (const tr of this.out) tr.lost();
      this._stepTx(rungs);
      this.waiting = false;
    }
    _ackBody() {
      const acks = [];
      for (const tr of this.inc.values()) {
        const [upto, runs, hi] = tr.report();
        acks.push([tr.tid, upto, runs, tr.count, ST_RUN, hi]);
      }
      for (const [tid, [st, grund]] of [...this.doneIn].slice(-16)) acks.push([tid, 0, [], 0, st, 0, ...st === ST_REJ ? [grund] : []]);
      const fin = [...this.peerBatchEnds].filter(([, e]) => e <= this.now() + 0.5).map(([b]) => b);
      if (fin.length) this.peerBatch = Math.max(this.peerBatch, ...fin);
      for (const b of [...this.peerBatchEnds.keys()]) if (b <= this.peerBatch) this.peerBatchEnds.delete(b);
      const obj = { acks, batch: this.peerBatch, empf: this._report(false) };
      if (this.testReq) obj.test = true;
      obj.dx = !!this.wantDuplex;
      if (this.retries) obj.nack = this.retries;
      if (this.aborted.length) obj.abbruch = [...this.aborted];
      if (this.modeKex && !this.initiator && this.nb) obj.nb = hex(this.nb);
      return js(obj);
    }
    _turn(t, prefix, data = true) {
      if (this.confirmPending && !prefix.some(([k]) => k === K_CONFIRM)) prefix = [[K_CONFIRM, this.confirmBody], ...prefix];
      const testNow = this.testReq || this.peerTest;
      if (testNow && !prefix.some(([k]) => k === K_ACK)) prefix = [...prefix, [K_ACK, null]];
      const cm = this._ctrlMode();
      const ctrl = prefix.map(([k, b]) => [k, k === K_ACK ? this._ackBody() : b]);
      const ctrlDurs = ctrl.map(([, b]) => ofdmFrameSeconds(cm.pid, cm.b, cm.ri, HEAD + b.length + TAG_LEN));
      const m = { ...this.txMode }, dataPkts = [];
      let probe = [];
      const bno = this.batchOut + 1;
      if (data && this.out.some((tr) => tr.canSend())) {
        const cap = Math.max(SEG, this._cap(m)), per = Math.max(1, Math.floor(cap / SEG));
        probe = [PROFILE_PROBE[m.pid]];
        const others = funkProfile(this.sessStufen).filter((p) => p !== m.pid);
        if (others.length && bno % 3 === 0) probe.push(PROFILE_PROBE[others[Math.floor(bno / 3) % others.length]]);
        const probeS = probeSeconds(probe) + 0.1 * probe.length, budget = this._budget(ctrlDurs.reduce((a, b) => a + b, 0) + probeS);
        const full = ofdmFrameSeconds(m.pid, m.b, m.ri, HEAD + DATA_HEAD + 6 * RUNS_PER_FRAME + per * SEG + TAG_LEN);
        let used = 0;
        const order = [...this.out].sort((a, b) => (a.art !== "text") - (b.art !== "text") || a.remaining() - b.remaining());
        for (const tr of order) {
          while (tr.canSend() && (!dataPkts.length || used + full <= budget)) {
            let take = tr.take(per), runs = toRuns(take);
            if (runs.length > RUNS_PER_FRAME) {
              const keep = /* @__PURE__ */ new Set();
              for (const [s, c] of runs.slice(0, RUNS_PER_FRAME)) for (let i = s; i < s + c; i++) keep.add(i);
              for (const i of take) if (!keep.has(i)) tr.retx.add(i);
              take = [...keep].sort((a, b) => a - b);
              runs = toRuns(take);
            }
            const payload = cat(...take.map((i) => tr.seg(i)));
            const flags = (tr.art === "datei" ? F_FILE : 0) | (tr.comp ? F_COMP : 0);
            const body = dataBody(tr.tid, flags, tr.lay.total, tr.lay.metaLen, bno, runs, payload);
            const dur = ofdmFrameSeconds(m.pid, m.b, m.ri, HEAD + body.length + TAG_LEN);
            dataPkts.push([tr, take, body, dur]);
            used += dur;
            for (const i of take) tr.inflight.set(i, bno);
          }
          if (dataPkts.length && used + full > budget) break;
        }
        if (!dataPkts.length || used < 3 && this.batchOut >= 2) probe = [];
      }
      if (testNow) probe = this._testProbes();
      let dataSig = null;
      if (dataPkts.length) {
        const durs = dataPkts.map((x) => x[3]);
        const pkts = dataPkts.map(([, , body], i) => {
          if (i === dataPkts.length - 1) {
            body = Uint8Array.from(body);
            body[4] |= F_LAST;
          }
          return pack(K_DATA, this._flags(), this.linkId, this._seq(), body, durs.slice(i + 1).reduce((a, b) => a + b, 0) + 0.1, (d) => this.sess.tag(d));
        });
        dataSig = this._frames(pkts, m, 0);
      }
      const probeSig = probe.length ? ofdmTestTx(this.fs, 0, null, probe, this._level(m)) : null;
      const tail = ((probeSig ? probeSig.length : 0) + (dataSig ? dataSig.length : 0)) / this.fs;
      const ctrlPkts = ctrl.map(([k, b], i) => pack(k, this._flags(), this.linkId, this._seq(), b, tail + ctrlDurs.slice(i + 1).reduce((a, x) => a + x, 0), (d) => this.sess.tag(d)));
      const parts = [];
      if (ctrlPkts.length) parts.push(this._frames(ctrlPkts, cm, this.leadS));
      if (probeSig) parts.push(parts.length ? probeSig : concatF([this._leadOnly(), probeSig]));
      if (dataSig) parts.push(parts.length ? dataSig : concatF([this._leadOnly(), dataSig]));
      if (!parts.length) return;
      const sig = concatF(parts), what = [];
      if (ctrlPkts.length) what.push(ctrl.map(([k]) => KIND_NAMES[k]).join(" + "));
      if (dataPkts.length) what.push(`${dataPkts.reduce((a, x) => a + x[1].length, 0)} Segmente mit ${modeText(m)}` + (probe.length ? " + Probe" : ""));
      if (testNow && !dataPkts.length) what.push("Qualitätstest-Proben");
      this.send(sig, "Direktverbindung: " + what.join(", "));
      const end = this.txEnd;
      if (testNow) {
        if (this.testReq) this.testSent = true;
        this.testReq = this.peerTest = false;
      }
      this.jitter = Math.random() * 0.4;
      if (ctrl.some(([k]) => k === K_ACK)) {
        this.oweAck = false;
        this.expectEnd = 0;
      }
      if (ctrl.some(([k]) => k === K_CONFIRM)) this.tConfirm = end + this.guardS + 10 + Math.random() * 3;
      if (dataPkts.length) {
        this.batchOut = bno;
        this.batchEnds.set(bno, end);
        for (const b of [...this.batchEnds.keys()]) if (b < bno - 8) this.batchEnds.delete(b);
        if (!this.duplex) {
          this.waiting = true;
          this.tWait = end + this.guardS + 6 + Math.random() * 1.5;
        }
      }
    }
    _leadOnly() {
      const fs = this.fs, lvl = this._level(this.txMode);
      if (this.leadS <= 0) return new Float64Array(Math.floor(0.02 * fs));
      const P0 = ofdmProfile(0);
      const x = leadTone(fs, Math.floor((P0.klo + P0.khi) / 2) * P0.df, OFDM_PEAK / Math.SQRT2 * 10 ** (lvl / 20) * 0.7, this.leadS);
      return concatF([new Float64Array(Math.floor(0.05 * fs)), x]);
    }
  };

  // src/funk/runner.js
  var PRE_S = 0.15;
  var POST_S = 0.15;
  var MAX_WAIT_S = 20;
  var LiveRunnerW = class {
    constructor(post) {
      this.post = post;
      this.eng = null;
      this.kr = null;
      this.krs = [];
    }
    ev(kind, data) {
      this.post(["ev", kind, data]);
    }
    start(cfg) {
      this.kr = cfg.kr;
      this.krs = cfg.krs || [cfg.kr];
      const keys = new LinkKeys(cfg.kr, !!cfg.public);
      this.eng = new LinkEngine(cfg.fs, keys, {
        kex: !!cfg.kex,
        duplex: !!cfg.duplex,
        stufen: cfg.stufen || "chat",
        leadS: cfg.leadS ?? 0.5,
        levelDb: cfg.levelDb ?? 0,
        txFix: cfg.txFix ?? "auto",
        rxFix: cfg.rxFix ?? "auto",
        txCr: cfg.txCr ?? "auto",
        rxCr: cfg.rxCr ?? "auto"
      });
      this.eng.autoReply = true;
      this.fs = cfg.fs;
      this.txBusyUntil = 0;
      this.busySince = 0;
      this.waiting = false;
      this.lastLevel = 0;
      this.stage = cfg.stage || 3;
      this.ev("log", `Live bereit – Schlüsselbund „${cfg.kr.name || "?"}“, Kennung ${keys.kennung}, ${cfg.fs} Hz.`);
      return { kennung: keys.kennung };
    }
    stop() {
      if (this.eng && this.eng.connected) this.eng.disconnect();
      this.eng = null;
    }
    setKeyring(kr, isPublic) {
      this.kr = kr;
      this.eng.setKeys(new LinkKeys(kr, !!isPublic));
    }
    setOptions(o) {
      this.eng.setOptions(o);
    }
    audio(blk) {
      const e = this.eng;
      if (!e) return;
      e.feed(blk);
      for (const [k, d] of e.step()) this._event(k, d);
      const t = e.now();
      if (t - this.lastLevel > 0.25) {
        this.lastLevel = t;
        const d = { db: e.rx.levelDb(), status: e.status() };
        if (LAST_CONST.seq !== this.constSeq && LAST_CONST.pts) {
          this.constSeq = LAST_CONST.seq;
          d.konst = { b: LAST_CONST.b, pts: Array.from(LAST_CONST.pts) };
        }
        this.ev("pegel", d);
      }
      while (e.tx.length) {
        if (!e.duplexActive && e.channelBusy() && t < this.busySince + MAX_WAIT_S) {
          if (!this.waiting) {
            this.ev("log", "Kanal belegt – warte mit dem Senden.");
            this.waiting = true;
          }
          break;
        }
        this.waiting = false;
        const [sig, what] = e.tx.shift();
        const now = e.rx.total, start = Math.max(now, this.txBusyUntil);
        this.txBusyUntil = start + sig.length + Math.floor((PRE_S + POST_S) * this.fs);
        if (!e.duplexActive) e.rx.mute((this.txBusyUntil - now) / this.fs + 0.5);
        const f32 = Float32Array.from(sig);
        this.post(["tx", f32, what], [f32.buffer]);
      }
      if (!e.tx.length || !e.channelBusy()) this.busySince = t;
    }
    async _event(kind, d) {
      if (kind === "sitzung") {
        try {
          if (d.itype === ITYPE_FILE) {
            const out = await this._tryKeys((kr) => decryptFile(d.payload, kr));
            this.ev("funk_datei", { name: out.name, data: out.data, size: out.size, kr: out.krName });
          } else {
            const code = d.itype === ITYPE_RAW ? b32Encode(d.payload) : new TextDecoder().decode(d.payload);
            const r = await this._tryKeys((kr) => decodeText(code, kr, d.itype === ITYPE_TEXT));
            this.ev("funk_text", { text: r.plain, stage: r.stage, kr: r.krName });
          }
        } catch (e) {
          this.ev("log", "Live-Funk-Nachricht empfangen, aber kein Schlüsselbund passt (" + e.message + ").");
        }
        return;
      }
      if (kind === "nachricht" && (d.ptype === PTYPE_RAW || d.ptype === PTYPE_TEXT)) {
        try {
          const code = d.ptype === PTYPE_RAW ? b32Encode(d.payload) : new TextDecoder().decode(d.payload);
          const r = await this._tryKeys((kr) => decodeText(code, kr, d.ptype === PTYPE_TEXT));
          this.ev("funk_text", { text: r.plain, stage: r.stage, kr: r.krName });
        } catch {
        }
        return;
      }
      if (kind === "test" || kind === "steuer" || kind === "sitzung_teil" || kind === "link_rahmen") {
        if (kind === "sitzung_teil") this.ev("log", d);
        return;
      }
      if (kind === "fehler") {
        const msg = d && (d.error || d);
        if (d && d.hdr && !this.eng.connected) return;
        this.ev("log", "⚠ " + msg);
        return;
      }
      this.ev(kind, d);
    }
    async _tryKeys(fn) {
      let last = null;
      for (const kr of [this.kr, ...this.krs.filter((k) => k !== this.kr && k.id !== this.kr.id)]) {
        try {
          const r = await fn(kr);
          r.krName = kr.name;
          return r;
        } catch (e) {
          last = e;
          if (e.kind !== "auth") break;
        }
      }
      throw last || new Error("kein Schlüsselbund");
    }
    connect() {
      this.eng.connect();
    }
    disconnect() {
      this.eng.disconnect();
    }
    test() {
      return this.eng.requestTest();
    }
    sendText(text) {
      if (this.eng.connected) return { tid: this.eng.sendText(text), via: "link" };
      return null;
    }
    sendFile(name, data) {
      if (!this.eng.connected) return null;
      return { tid: this.eng.sendFile(name, data, "", true), via: "link" };
    }
    /** Live-Funk ohne Verbindung (wie die App): Nachricht verschlüsselt als Sitzung an alle, die zuhören */
    async broadcast(text, stage) {
      const code = await encodeText(text, this.kr, stage);
      const [payload, itype] = stage >= 2 ? [b32Decode(code), ITYPE_RAW] : [new TextEncoder().encode(code), ITYPE_TEXT];
      this.eng.startSender(new LiveSender(this.eng, payload, itype, { mode: [0, 2, 0, "leistung"], probe: true, extraPct: 15, frameS: 8 }));
      return { via: "funk", bytes: payload.length };
    }
    async broadcastFile(name, data, stage) {
      const enc2 = await encryptFile(data, name, Math.max(2, stage), this.kr);
      if (enc2.length > 4 << 20) throw new Error("Datei zu groß für Live-Funk (Grenze 4 MiB).");
      this.eng.startSender(new LiveSender(this.eng, enc2, ITYPE_FILE, { mode: [0, 2, 0, "leistung"], probe: true, extraPct: 15, frameS: 8 }));
      return { via: "funk", bytes: enc2.length };
    }
    cancelBroadcast() {
      if (this.eng.sender) this.eng.sender.cancel();
    }
  };

  // src/sync.js
  var import_pako3 = __toESM(require_pako(), 1);
  var FORMAT = "tropfen-sync";
  var VERSION = 1;
  var KDF = { t: 3, m: 64 * 1024, p: 1 };
  var MAX_BLOB = 8 << 20;
  var SKIP = /* @__PURE__ */ new Set(["erstellt", "pruefsumme", "herkunft", "name"]);
  var SyncError = class extends Error {
    constructor(m, kind = "sync") {
      super(m);
      this.kind = kind;
    }
  };
  function canon(v) {
    if (v === null || v === void 0) return "null";
    if (v === true) return "true";
    if (v === false) return "false";
    if (typeof v === "number") {
      if (!Number.isFinite(v)) throw new SyncError("Sync: ungültige Zahl.");
      return String(v);
    }
    if (typeof v === "string") return JSON.stringify(v);
    if (Array.isArray(v)) return "[" + v.map(canon).join(",") + "]";
    return "{" + Object.keys(v).sort().map((k) => JSON.stringify(k) + ":" + canon(v[k])).join(",") + "}";
  }
  var canonB = (v) => utf8(canon(v));
  function b64(b) {
    let s = "";
    for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode.apply(null, b.subarray(i, i + 32768));
    return btoa(s);
  }
  function unb64(s, n) {
    let bin;
    try {
      if (typeof s !== "string" || !/^[A-Za-z0-9+/]*={0,2}$/.test(s)) throw 0;
      bin = atob(s);
    } catch {
      throw new SyncError("Sync-Datei beschädigt (Base64).");
    }
    const o = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) o[i] = bin.charCodeAt(i);
    if (n != null && o.length !== n) throw new SyncError("Sync-Datei beschädigt (Länge).");
    return o;
  }
  function key(password, salt, t, m, p) {
    if (!password) throw new SyncError("Bitte ein Sync-Passwort angeben (auf allen Geräten dasselbe).", "input");
    return argon2id(utf8(password.normalize("NFKC")), salt, t, m, p, 32);
  }
  function seal(state, password, opts = {}) {
    const salt = opts.salt || randomBytes(16), nonce = opts.nonce || randomBytes(24);
    const t = opts.t || KDF.t, m = opts.m || KDF.m, p = opts.p || KDF.p;
    const head = { format: FORMAT, v: VERSION, kdf: "argon2id", t, m, p, salt: b64(salt) };
    const ct = xcEnc(import_pako3.default.deflate(canonB(state), { level: 9 }), canonB(head), nonce, key(password, salt, t, m, p));
    return utf8(canon({ ...head, nonce: b64(nonce), ct: b64(ct) }) + "\n");
  }
  function unseal(blob, password) {
    if (blob.length > MAX_BLOB) throw new SyncError("Sync-Datei ist zu groß.");
    let o;
    try {
      o = JSON.parse(fromUtf8(blob).replace(/^﻿/, ""));
    } catch {
      throw new SyncError("Das ist keine Tropfen-Sync-Datei.", "input");
    }
    if (!o || typeof o !== "object" || o.format !== FORMAT) throw new SyncError("Das ist keine Tropfen-Sync-Datei.", "input");
    if (o.v !== VERSION || o.kdf !== "argon2id") throw new SyncError(`Sync-Datei-Version ${o.v} wird nicht unterstützt – Tropfen aktualisieren.`);
    const { t, m, p } = o, int = (x) => Number.isInteger(x);
    if (!(int(t) && int(m) && int(p) && t >= 1 && t <= 10 && m >= 8192 && m <= 1 << 20 && p >= 1 && p <= 8))
      throw new SyncError("Sync-Datei: ungültige Schlüssel-Parameter.");
    const head = { format: o.format, v: o.v, kdf: o.kdf, t, m, p, salt: o.salt };
    const salt = unb64(o.salt, 16), nonce = unb64(o.nonce, 24), ct = unb64(o.ct);
    const raw = xcDec(ct, canonB(head), nonce, key(password, salt, t, m, p));
    if (!raw) throw new SyncError("Falsches Sync-Passwort (oder die Sync-Datei wurde verändert).", "key");
    let st;
    try {
      st = JSON.parse(fromUtf8(import_pako3.default.inflate(raw)));
    } catch {
      throw new SyncError("Sync-Inhalt beschädigt.");
    }
    return checkState(st);
  }
  function cleanName(name) {
    let n = String(name || "").replace(/[\x00-\x1f\x7f]/g, "").trim().replace(/\s+/g, " ");
    n = Array.from(n).slice(0, 60).join("");
    if (!n) throw new SyncError("Bitte einen Namen angeben.", "input");
    return n;
  }
  var itemId = (name) => "bund:" + hex(sha256(utf8(cleanName(name).toLowerCase()))).slice(0, 16);
  function contentHash(bund) {
    const o = {};
    for (const k of Object.keys(bund)) if (!SKIP.has(k)) o[k] = bund[k];
    return hex(sha256(canonB(o))).slice(0, 16);
  }
  function validBund(b) {
    try {
      bundleParse(JSON.stringify(b));
      return true;
    } catch {
      return false;
    }
  }
  function checkState(st) {
    if (!st || typeof st !== "object" || !st.items || typeof st.items !== "object") throw new SyncError("Sync-Inhalt ungültig.");
    const out = {};
    for (const [id, it] of Object.entries(st.items)) {
      if (!it || it.k !== "bund" || !Number.isInteger(it.t) || typeof it.dev !== "string" || typeof it.name !== "string") continue;
      if (it.del === true) {
        out[id] = { k: "bund", name: it.name, t: it.t, dev: it.dev, del: true };
        continue;
      }
      if (!validBund(it.bund)) continue;
      out[id] = { k: "bund", name: it.name, bund: it.bund, t: it.t, dev: it.dev, del: false };
    }
    return { items: out };
  }
  var newer = (a, b) => a.t !== b.t ? a.t > b.t : a.dev > b.dev;
  function merge(...states) {
    const out = {};
    for (const st of states) for (const [id, it] of Object.entries(st.items)) if (!out[id] || newer(it, out[id])) out[id] = it;
    return { items: out };
  }
  function newDevice() {
    return { dev: hex(randomBytes(8)), known: {} };
  }
  function bundOf(kr) {
    if (kr._bund && kr._bundFp === kr.fingerabdruck) return { ...kr._bund, name: cleanName(kr.name) };
    const b = JSON.parse(bundleToJson({ ...kr, name: cleanName(kr.name) }));
    delete b.pruefsumme;
    return b;
  }
  function localState(keyrings, dev, now = Date.now()) {
    const items = {}, seen = /* @__PURE__ */ new Set();
    for (const kr of keyrings) {
      let name;
      try {
        name = cleanName(kr.name);
      } catch {
        continue;
      }
      const b = bundOf(kr), id = itemId(name), h2 = contentHash(b), k = dev.known[id];
      seen.add(id);
      items[id] = k && k.h === h2 && !k.del ? { k: "bund", name, bund: b, t: k.t, dev: k.dev, del: false } : { k: "bund", name, bund: b, t: now, dev: dev.dev, del: false };
    }
    for (const [id, k] of Object.entries(dev.known)) {
      if (seen.has(id)) continue;
      items[id] = k.del ? { k: "bund", name: k.name || "?", t: k.t, dev: k.dev, del: true } : { k: "bund", name: k.name || "?", t: now, dev: dev.dev, del: true };
    }
    return { items };
  }
  function applyState(state, keyrings, dev, newId = () => hex(randomBytes(6))) {
    const byId = /* @__PURE__ */ new Map();
    for (const kr of keyrings) {
      try {
        byId.set(itemId(kr.name), kr);
      } catch {
      }
    }
    const stats = { neu: 0, geaendert: 0, geloescht: 0 };
    let out = keyrings.slice();
    for (const [id, it] of Object.entries(state.items)) {
      const cur = byId.get(id);
      if (it.del) {
        if (cur) {
          out = out.filter((x) => x !== cur);
          stats.geloescht++;
        }
        dev.known[id] = { t: it.t, dev: it.dev, h: null, name: it.name, del: true };
        continue;
      }
      const b = { ...it.bund, name: cleanName(it.name) }, h2 = contentHash(b);
      if (!(cur && contentHash(bundOf(cur)) === h2 && cur.name === b.name)) {
        const kr = bundleParse(JSON.stringify(b), b.name);
        delete kr.warn;
        kr.id = cur ? cur.id : newId();
        kr._bund = b;
        kr._bundFp = kr.fingerabdruck;
        out = cur ? out.map((x) => x === cur ? kr : x) : out.concat(kr);
        stats[cur ? "geaendert" : "neu"]++;
      }
      dev.known[id] = { t: it.t, dev: it.dev, h: h2, name: it.name, del: false };
    }
    return { keyrings: out, stats };
  }
  function sameState(a, b) {
    return canon(a) === canon(b);
  }

  // src/searchidx.js
  var import_pako4 = __toESM(require_pako(), 1);
  var MAX_ENTRIES = 2e4;
  var MAX_TEXT = 4e3;
  var DISCORD_EPOCH = 1420070400000n;
  function snowflakeTime(id) {
    try {
      return Number((BigInt(id) >> 22n) + DISCORD_EPOCH);
    } catch {
      return 0;
    }
  }
  function keyFor(kr) {
    const ikm = sha512(cat(utf8("Tropfen/suche|"), lp(
      nfkc(kr.s1_master),
      nfkc(kr.s2_master),
      nfkc(kr.s3_master),
      utf8(kr.s3_zusatzschluessel || "")
    )));
    return hkdf512(ikm, utf8("Tropfen/suche"), utf8("v1|" + kr.id), 32);
  }
  var aadFor2 = (kr) => utf8("Tropfen/suche/v1|" + kr.id);
  function seal2(kr, entries) {
    const nonce = randomBytes(24);
    const body = import_pako4.default.deflate(utf8(JSON.stringify(entries)));
    return { v: 1, n: b64(nonce), c: b64(xcEnc(body, aadFor2(kr), nonce, keyFor(kr))) };
  }
  function open(kr, box) {
    try {
      if (!box || box.v !== 1) return null;
      const pt = xcDec(unb64(box.c), aadFor2(kr), unb64(box.n, 24), keyFor(kr));
      if (!pt) return null;
      const e = JSON.parse(fromUtf8(import_pako4.default.inflate(pt)));
      return Array.isArray(e) ? e.filter((x) => Array.isArray(x) && x.length === 4 && typeof x[3] === "string") : null;
    } catch {
      return null;
    }
  }
  var norm = (s) => (s || "").normalize("NFKC").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
  function parseQuery(q) {
    const r = { all: [], not: [], chan: null, from: 0, to: Infinity };
    const toks = (q || "").match(/-?"[^"]*"|\S+/g) || [];
    const day = (s) => {
      const m = /^(\d{1,2})\.(\d{1,2})\.(\d{4})$/.exec(s);
      return m ? new Date(+m[3], +m[2] - 1, +m[1]).getTime() : NaN;
    };
    for (let t of toks) {
      const neg = t.startsWith("-") && t.length > 1;
      if (neg) t = t.slice(1);
      const m = /^(kanal|channel|von|from|bis|to):(.+)$/i.exec(t);
      if (m && !neg) {
        const k = m[1].toLowerCase(), v = m[2];
        if (k === "kanal" || k === "channel") {
          r.chan = norm(v.replace(/^#/, ""));
          continue;
        }
        const d = day(v);
        if (!isNaN(d)) {
          if (k === "von" || k === "from") r.from = d;
          else r.to = d + 864e5 - 1;
          continue;
        }
      }
      t = norm(t.replace(/^"|"$/g, ""));
      if (!t) continue;
      (neg ? r.not : r.all).push(t);
    }
    return r;
  }
  function search(entries, q, chanName = () => "", limit = 200) {
    const p = parseQuery(q);
    if (!p.all.length && !p.chan && !p.from && p.to === Infinity) return [];
    const out = [];
    for (const e of entries) {
      if (e.t < p.from || e.t > p.to) continue;
      if (p.chan && !norm(chanName(e.cid)).replace(/^#/, "").includes(p.chan)) continue;
      const n = e.n || (e.n = norm(e.text));
      if (p.all.every((w) => n.includes(w)) && !p.not.some((w) => n.includes(w))) out.push(e);
    }
    const sid = (e) => String(e.mid).padStart(20, "0");
    out.sort((a, b) => b.t - a.t || (sid(b) > sid(a) ? 1 : sid(b) < sid(a) ? -1 : 0));
    return out.slice(0, limit);
  }
  function snippet(text, q, width = 120) {
    const p = parseQuery(q), n = norm(text);
    let at = -1, len = 0;
    for (const w of p.all) {
      const i = n.indexOf(w);
      if (i >= 0 && (at < 0 || i < at)) {
        at = i;
        len = w.length;
      }
    }
    if (at < 0 || n.length !== text.length) return [text.slice(0, width) + (text.length > width ? " …" : ""), "", ""];
    const s = Math.max(0, at - Math.floor((width - len) / 2)), e = Math.min(text.length, s + width);
    return [(s > 0 ? "… " : "") + text.slice(s, at), text.slice(at, at + len), text.slice(at + len, e) + (e < text.length ? " …" : "")];
  }

  // src/qrbund.js
  var import_pako5 = __toESM(require_pako(), 1);
  var URL_PREFIX = "https://chaosmax4-hash.github.io/tropfen/#qr1=";
  var MARK = "#qr1=";
  var CODE_ALPHA = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
  var KDF2 = [3, 64 * 1024, 1];
  var QRError = class extends Error {
    constructor(m, kind = "qr") {
      super(m);
      this.kind = kind;
    }
  };
  function b64u(b) {
    let s = "";
    for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode.apply(null, b.subarray(i, i + 32768));
    return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  }
  function unb64u(s) {
    s = String(s).replace(/\s+/g, "").replace(/-/g, "+").replace(/_/g, "/");
    s += "=".repeat((4 - s.length % 4) % 4);
    const bin = atob(s), o = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) o[i] = bin.charCodeAt(i);
    return o;
  }
  var canonB2 = (o) => utf8(canon(o));
  function newCode() {
    const r = randomBytes(8);
    let c = "";
    for (const x of r) c += CODE_ALPHA[x % 32];
    return c.slice(0, 4) + "-" + c.slice(4);
  }
  var normCode = (c) => (c || "").normalize("NFKC").toUpperCase().replace(/[^\p{L}\p{N}]/gu, "");
  function key2(code, salt) {
    const c = normCode(code);
    if (c.length < 6) throw new QRError("Bitte den Code zum QR eingeben (8 Zeichen).", "code");
    return argon2id(utf8(c.replace(/[^\x00-\x7f]/g, "")), salt, KDF2[0], KDF2[1], KDF2[2], 32);
  }
  var randHex = (n) => hex(randomBytes(n));
  function make(bund, minutes = 15, code = "", now = Date.now() / 1e3) {
    minutes = Math.max(1, Math.min(24 * 60, minutes));
    const id = randHex(12), exp = Math.floor(now + minutes * 60);
    let body;
    if (code) {
      const salt = randomBytes(16), nonce = randomBytes(24);
      const ct = xcEnc(import_pako5.default.deflate(canonB2(bund), { level: 9 }), utf8(`Tropfen/qr1|${id}|${exp}`), nonce, key2(code, salt));
      body = { v: 1, id, exp, s: b64u(salt), n: b64u(nonce), c: b64u(ct) };
    } else body = { v: 1, id, exp, b: bund };
    return { text: URL_PREFIX + b64u(import_pako5.default.deflate(canonB2(body), { level: 9 })), id, exp, code: code || "" };
  }
  var looksLike = (t) => typeof t === "string" && (t.includes(MARK) || /^\s*tropfen-qr1:/i.test(t));
  function peek(text) {
    let t = String(text || "").trim();
    if (t.includes(MARK)) t = t.split(MARK)[1];
    else if (/^tropfen-qr1:/i.test(t)) t = t.slice(t.indexOf(":") + 1);
    else throw new QRError("Das ist kein Tropfen-QR.");
    t = t.split("&")[0];
    let body;
    try {
      const raw = unb64u(t);
      if (raw.length > 64 << 10) throw 0;
      const out = import_pako5.default.inflate(raw);
      if (out.length > 256 << 10) throw 0;
      body = JSON.parse(fromUtf8(out));
    } catch {
      throw new QRError("Tropfen-QR beschädigt oder unvollständig.");
    }
    if (!body || body.v !== 1 || typeof body.id !== "string" || !Number.isInteger(body.exp)) throw new QRError("Tropfen-QR: unbekannte Version – Tropfen aktualisieren.");
    return { id: body.id, exp: body.exp, needsCode: "c" in body, body };
  }
  function open2(text, code = "", used = [], now = Date.now() / 1e3) {
    const h2 = peek(text), body = h2.body;
    if (used.includes(h2.id)) throw new QRError("Dieser QR wurde auf diesem Gerät schon benutzt (jeder Einmal-QR gilt nur einmal).", "used");
    if (now > h2.exp) throw new QRError("Dieser QR ist abgelaufen – bitte beim Absender einen neuen zeigen lassen.", "expired");
    let b;
    if (h2.needsCode) {
      if (!code) throw new QRError("Dieser QR ist mit einem Code geschützt – bitte den Code eingeben.", "code");
      let pt = null;
      try {
        pt = xcDec(unb64u(body.c), utf8(`Tropfen/qr1|${body.id}|${body.exp}`), unb64u(body.n), key2(code, unb64u(body.s)));
      } catch (e) {
        if (e instanceof QRError) throw e;
        pt = null;
      }
      if (!pt) throw new QRError("Code falsch (oder der QR wurde verändert).", "code");
      try {
        b = JSON.parse(fromUtf8(import_pako5.default.inflate(pt)));
      } catch {
        throw new QRError("Tropfen-QR: Inhalt ungültig.");
      }
    } else b = body.b;
    if (!b || typeof b !== "object" || Array.isArray(b)) throw new QRError("Tropfen-QR: Inhalt ungültig.");
    return { id: h2.id, bund: b };
  }

  // src/worker.js
  var LIVE = null;
  var POST = () => {
  };
  function splitParts(text, kr, until, limit) {
    const len = (t) => outLength(s1Only(t, kr), until);
    const cps = Array.from(text);
    if (len(text) <= limit) return [text];
    const parts = [];
    let rest = cps;
    while (rest.length) {
      if (len(rest.join("")) <= limit) {
        parts.push(rest.join(""));
        break;
      }
      let lo = 1, hi = rest.length - 1;
      if (len(rest[0]) > limit) throw new TropfenError("Zeichenlimit zu klein für Stufe " + until + ".", "input");
      while (lo < hi) {
        const mid = lo + hi + 1 >> 1;
        if (len(rest.slice(0, mid).join("")) <= limit) lo = mid;
        else hi = mid - 1;
      }
      let cut = lo;
      for (let k = lo; k > lo * 0.6; k--) if (/\s/.test(rest[k - 1])) {
        cut = k;
        break;
      }
      parts.push(rest.slice(0, cut).join(""));
      rest = rest.slice(cut);
    }
    return parts;
  }
  var OPS = {
    async init(wasm) {
      await initCore(wasm);
      return true;
    },
    ping() {
      return "pong";
    },
    idxSeal(kr, entries) {
      return seal2(kr, entries);
    },
    idxOpen(kr, box) {
      return open(kr, box);
    },
    qrMake(kr, minutes, code) {
      return make(JSON.parse(bundleToJson(kr)), minutes, code);
    },
    qrPeek(text) {
      const h2 = peek(text);
      return { id: h2.id, exp: h2.exp, needsCode: h2.needsCode };
    },
    qrOpen(text, code, used, name) {
      const r = open2(text, code, used || []);
      return { id: r.id, k: bundleParse(JSON.stringify(r.bund), name || r.bund.name || "") };
    },
    async encode(text, kr, until) {
      return encodeText(text, kr, until);
    },
    async encodeParts(text, kr, until, limit) {
      const parts = splitParts(text, kr, until, limit), out = [];
      for (const p of parts) out.push({ plain: p, code: await encodeText(p, kr, until) });
      return out;
    },
    async decode(s, kr, allowS1) {
      return decodeText(s, kr, allowS1);
    },
    async encryptFile(data, name, stage, kr, opts) {
      return encryptFile(data, name, stage, kr, opts || {});
    },
    async decryptFile(data, kr) {
      return decryptFile(data, kr);
    },
    fingerprint(kr) {
      return fingerprint(kr);
    },
    bundleToJson(kr) {
      return bundleToJson(kr);
    },
    bundleParse(text, name) {
      return bundleParse(text, name);
    },
    live_start(cfg) {
      LIVE = new LiveRunnerW((m, tr) => POST(m, tr));
      return LIVE.start(cfg);
    },
    live_stop() {
      if (LIVE) LIVE.stop();
      LIVE = null;
      return true;
    },
    live_audio(blk) {
      if (LIVE) LIVE.audio(blk);
    },
    live_connect() {
      LIVE.connect();
      return true;
    },
    live_disconnect() {
      LIVE.disconnect();
      return true;
    },
    live_test() {
      return LIVE.test();
    },
    live_text(text) {
      return LIVE.sendText(text);
    },
    live_file(name, data) {
      return LIVE.sendFile(name, data);
    },
    async live_broadcast(text, stage) {
      return LIVE.broadcast(text, stage);
    },
    async live_broadcast_file(name, data, stage) {
      return LIVE.broadcastFile(name, data, stage);
    },
    live_options(o) {
      LIVE.setOptions(o);
      return true;
    },
    live_keyring(kr, pub) {
      LIVE.setKeyring(kr, pub);
      return true;
    },
    live_cancel() {
      LIVE.cancelBroadcast();
      return true;
    },
    forget() {
      forgetKeys();
      return true;
    },
    tarBuild(files, dirs) {
      return tarBuild(files, dirs);
    },
    // Geräte-Sync (Argon2id 64 MiB + Zusammenführen im Rechen-Thread)
    sync_run(keyrings, dev, blobs, pw2) {
      dev = dev && dev.dev ? dev : newDevice();
      const remote = blobs.map((b) => unseal(b, pw2));
      const merged = merge(localState(keyrings, dev), ...remote);
      const r = applyState(merged, keyrings, dev);
      const upload = !remote.length || remote.length > 1 || remote.some((x) => !sameState(x, merged)) ? seal(merged, pw2) : null;
      const count = Object.values(merged.items).filter((it) => !it.del).length;
      return { keyrings: r.keyrings, stats: { ...r.stats, eintraege: count }, dev, upload };
    },
    sync_export(keyrings, dev, pw2) {
      dev = dev && dev.dev ? dev : newDevice();
      const st = localState(keyrings, dev);
      applyState(st, keyrings, dev);
      return { blob: seal(st, pw2), dev };
    }
  };
  async function runOp(op, args) {
    const f = OPS[op];
    if (!f) throw new Error("unbekannt: " + op);
    return f(...args);
  }
  if (typeof WorkerGlobalScope !== "undefined" && typeof self !== "undefined" && self instanceof WorkerGlobalScope) {
    POST = (m, tr) => self.postMessage({ live: m }, tr || []);
    self.onmessage = async (ev) => {
      const { id, op, args } = ev.data;
      if (id == null) {
        try {
          await runOp(op, args);
        } catch (e) {
          POST(["ev", "log", "⚠ " + (e && e.message || e)]);
        }
        return;
      }
      try {
        const r = await runOp(op, args);
        self.postMessage({ id, ok: true, r }, r && r.data instanceof Uint8Array ? [r.data.buffer] : r instanceof Uint8Array ? [r.buffer] : []);
      } catch (e) {
        self.postMessage({ id, ok: false, err: e && e.message || String(e), kind: e && e.kind || "error" });
      }
    };
  }

  // src/engine.js
  function b642(s) {
    const bin = atob(s), o = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) o[i] = bin.charCodeAt(i);
    return o;
  }
  var Engine = class {
    constructor() {
      this.mode = null;
      this.worker = null;
      this.seq = 0;
      this.wait = /* @__PURE__ */ new Map();
      this.chain = Promise.resolve();
      this.busy = 0;
    }
    async start() {
      const wasm = b642(tropfen_wasm_default);
      try {
        const url = URL.createObjectURL(new Blob([tropfen_worker_src_default], { type: "text/javascript" }));
        this.worker = new Worker(url);
        URL.revokeObjectURL(url);
        this.worker.onmessage = (ev) => {
          if (ev.data.live) {
            this.onLive && this.onLive(ev.data.live);
            return;
          }
          const w = this.wait.get(ev.data.id);
          if (!w) return;
          this.wait.delete(ev.data.id);
          if (ev.data.ok) w.res(ev.data.r);
          else {
            const e = new Error(ev.data.err);
            e.kind = ev.data.kind;
            w.rej(e);
          }
        };
        this.worker.onerror = (ev) => {
          for (const w of this.wait.values()) w.rej(new Error(ev.message || "Worker-Fehler"));
          this.wait.clear();
        };
        await Promise.race([this._post("init", [wasm]), new Promise((_, rej) => setTimeout(() => rej(new Error("Worker antwortet nicht")), 1e4))]);
        this.mode = "worker";
      } catch (e) {
        try {
          this.worker && this.worker.terminate();
        } catch {
        }
        this.worker = null;
        await runOp("init", [wasm]);
        this.mode = "local";
      }
      return this.mode;
    }
    _post(op, args) {
      const id = ++this.seq;
      return new Promise((res, rej) => {
        this.wait.set(id, { res, rej });
        this.worker.postMessage({ id, op, args });
      });
    }
    /** Aufträge nacheinander (Argon2id 320 MiB nie doppelt gleichzeitig) */
    call(op, ...args) {
      const run = async () => {
        this.busy++;
        try {
          if (this.worker) return await this._post(op, args);
          await new Promise((r) => setTimeout(r, 30));
          return await runOp(op, args);
        } finally {
          this.busy--;
        }
      };
      const p = this.chain.then(run, run);
      this.chain = p.catch(() => {
      });
      return p;
    }
    /** ohne Antwort (Audio für den Live-Link) */
    post(op, args, transfer) {
      if (this.worker) this.worker.postMessage({ op, args }, transfer || []);
    }
    /** direkt, nicht hinter anderen Aufträgen eingereiht (Live-Befehle) */
    direct(op, ...args) {
      if (!this.worker) return Promise.reject(new Error("Live-Link braucht den eigenen Rechen-Thread (Web Worker) – in dieser Discord-Version nicht verfügbar."));
      return this._post(op, args);
    }
    stop() {
      try {
        this.worker && this.worker.terminate();
      } catch {
      }
      for (const w of this.wait.values()) w.rej(new Error("beendet"));
      this.wait.clear();
      this.worker = null;
    }
  };

  // src/voice.js
  var VOICE_PREFIX = "Sprachnachricht-";
  var VOICE_FS = 8e3;
  var MAX_VOICE_S = 60;
  var BLOCK = 256;
  var SPB = (BLOCK - 4) * 2 + 1;
  var STEP = [
    7,
    8,
    9,
    10,
    11,
    12,
    13,
    14,
    16,
    17,
    19,
    21,
    23,
    25,
    28,
    31,
    34,
    37,
    41,
    45,
    50,
    55,
    60,
    66,
    73,
    80,
    88,
    97,
    107,
    118,
    130,
    143,
    157,
    173,
    190,
    209,
    230,
    253,
    279,
    307,
    337,
    371,
    408,
    449,
    494,
    544,
    598,
    658,
    724,
    796,
    876,
    963,
    1060,
    1166,
    1282,
    1411,
    1552,
    1707,
    1878,
    2066,
    2272,
    2499,
    2749,
    3024,
    3327,
    3660,
    4026,
    4428,
    4871,
    5358,
    5894,
    6484,
    7132,
    7845,
    8630,
    9493,
    10442,
    11487,
    12635,
    13899,
    15289,
    16818,
    18500,
    20350,
    22385,
    24623,
    27086,
    29794,
    32767
  ];
  var IDX = [-1, -1, -1, -1, 2, 4, 6, 8];
  var clamp16 = (v) => v < -32768 ? -32768 : v > 32767 ? 32767 : v;
  var clampI = (i) => i < 0 ? 0 : i > 88 ? 88 : i;
  var p2 = (n) => String(n).padStart(2, "0");
  function voiceName(d = /* @__PURE__ */ new Date()) {
    return `${VOICE_PREFIX}${d.getFullYear()}${p2(d.getMonth() + 1)}${p2(d.getDate())}-${p2(d.getHours())}${p2(d.getMinutes())}${p2(d.getSeconds())}.wav`;
  }
  var isVoice = (name) => {
    const b = String(name || "").split(/[\\/]/).pop();
    return b.startsWith(VOICE_PREFIX) && b.toLowerCase().endsWith(".wav");
  };
  function imaEncode(samples) {
    const n = samples.length, blocks = Math.max(1, Math.ceil(n / SPB)), out = new Uint8Array(blocks * BLOCK);
    let idx = 0, o = 0;
    for (let a = 0; a < Math.max(n, 1); a += SPB) {
      const get = (i) => a + i < n ? samples[a + i] | 0 : 0;
      let pred = get(0);
      out[o] = pred & 255;
      out[o + 1] = pred >> 8 & 255;
      out[o + 2] = idx;
      out[o + 3] = 0;
      o += 4;
      let lo = -1;
      for (let i = 1; i < SPB; i++) {
        let step = STEP[idx], diff = get(i) - pred, code = 0;
        if (diff < 0) {
          code = 8;
          diff = -diff;
        }
        let vp = step >> 3;
        if (diff >= step) {
          code |= 4;
          diff -= step;
          vp += step;
        }
        step >>= 1;
        if (diff >= step) {
          code |= 2;
          diff -= step;
          vp += step;
        }
        step >>= 1;
        if (diff >= step) {
          code |= 1;
          vp += step;
        }
        pred = clamp16(code & 8 ? pred - vp : pred + vp);
        idx = clampI(idx + IDX[code & 7]);
        if (lo < 0) lo = code;
        else {
          out[o++] = lo | code << 4;
          lo = -1;
        }
      }
    }
    return out;
  }
  function imaDecode(data, n = null, block = BLOCK) {
    const out = [];
    for (let a = 0; a + 3 < data.length; a += block) {
      let pred = (data[a] | data[a + 1] << 8) << 16 >> 16, idx = Math.min(88, data[a + 2]);
      out.push(pred);
      const end = Math.min(data.length, a + block);
      for (let j = a + 4; j < end; j++) for (const c of [data[j] & 15, data[j] >> 4]) {
        const step = STEP[idx];
        let vp = step >> 3;
        if (c & 4) vp += step;
        if (c & 2) vp += step >> 1;
        if (c & 1) vp += step >> 2;
        pred = clamp16(c & 8 ? pred - vp : pred + vp);
        idx = clampI(idx + IDX[c & 7]);
        out.push(pred);
      }
    }
    return n == null ? out : out.slice(0, n);
  }
  var u322 = (v) => [v & 255, v >> 8 & 255, v >> 16 & 255, v >>> 24 & 255];
  var u162 = (v) => [v & 255, v >> 8 & 255];
  var tag = (s) => [...s].map((c) => c.charCodeAt(0));
  function wavIma(samples, fs = VOICE_FS) {
    const data = imaEncode(samples), n = samples.length;
    const fmt = [...u162(17), ...u162(1), ...u322(fs), ...u322(Math.floor(fs * BLOCK / SPB)), ...u162(BLOCK), ...u162(4), ...u162(2), ...u162(SPB)];
    const head = [...tag("fmt "), ...u322(fmt.length), ...fmt, ...tag("fact"), ...u322(4), ...u322(n), ...tag("data"), ...u322(data.length)];
    const out = new Uint8Array(12 + head.length + data.length);
    out.set([...tag("RIFF"), ...u322(4 + head.length + data.length), ...tag("WAVE")]);
    out.set(head, 12);
    out.set(data, 12 + head.length);
    return out;
  }
  function wavRead(b) {
    const td = new TextDecoder(), s4 = (i) => td.decode(b.subarray(i, i + 4)), r32 = (i) => (b[i] | b[i + 1] << 8 | b[i + 2] << 16 | b[i + 3] << 24) >>> 0, r16 = (i) => b[i] | b[i + 1] << 8;
    if (s4(0) !== "RIFF" || s4(8) !== "WAVE") throw new Error("Keine WAV-Datei.");
    let pos = 12, fmt = null, raw = null, fact = null;
    while (pos + 8 <= b.length) {
      const id = s4(pos), ln = r32(pos + 4), body = b.subarray(pos + 8, pos + 8 + ln);
      pos += 8 + ln + (ln & 1);
      if (id === "fmt ") fmt = body;
      else if (id === "data") raw = body;
      else if (id === "fact" && ln >= 4) fact = r32(pos - ln - (ln & 1));
    }
    if (!fmt || !raw) throw new Error("WAV unvollständig.");
    const tg = fmt[0] | fmt[1] << 8, ch = fmt[2] | fmt[3] << 8, fs = (fmt[4] | fmt[5] << 8 | fmt[6] << 16 | fmt[7] << 24) >>> 0, align = fmt[12] | fmt[13] << 8, bits = fmt[14] | fmt[15] << 8;
    if (tg === 17 && ch === 1) return { fs, x: Float32Array.from(imaDecode(raw, fact, align), (v) => v / 32768) };
    if (tg === 1 && bits === 16) {
      const n = Math.floor(raw.length / 2 / ch), x = new Float32Array(n);
      for (let i = 0; i < n; i++) x[i] = (r16Of(raw, 2 * i * ch) << 16 >> 16) / 32768;
      return { fs, x };
    }
    throw new Error("WAV-Format wird für Sprachnachrichten nicht unterstützt.");
  }
  var r16Of = (b, i) => b[i] | b[i + 1] << 8;
  function resample(x, fsIn, fsOut) {
    if (fsIn === fsOut || !x.length) return Float64Array.from(x);
    let y = Float64Array.from(x);
    if (fsOut < fsIn) {
      const fc = 0.45 * fsOut / fsIn, L = 63, h2 = new Float64Array(L);
      let sum = 0;
      for (let i = 0; i < L; i++) {
        const t = i - (L - 1) / 2, s = t === 0 ? 1 : Math.sin(Math.PI * 2 * fc * t) / (Math.PI * 2 * fc * t);
        h2[i] = 2 * fc * s * (0.54 - 0.46 * Math.cos(2 * Math.PI * i / (L - 1)));
        sum += h2[i];
      }
      const z = new Float64Array(y.length), half = L - 1 >> 1;
      for (let i = 0; i < y.length; i++) {
        let acc = 0;
        for (let k = 0; k < L; k++) {
          const j = i + half - k;
          if (j >= 0 && j < y.length) acc += y[j] * h2[k];
        }
        z[i] = acc / sum;
      }
      y = z;
    }
    const n = Math.round(y.length * fsOut / fsIn), out = new Float64Array(n);
    for (let i = 0; i < n; i++) {
      const t = i * fsIn / fsOut, j = Math.floor(t), f = t - j;
      out[i] = j + 1 < y.length ? y[j] * (1 - f) + y[j + 1] * f : y[y.length - 1];
    }
    return out;
  }
  function toVoice(x, fsIn) {
    let y = resample(x, fsIn, VOICE_FS);
    y = y.subarray(0, MAX_VOICE_S * VOICE_FS);
    if (!y.length) throw new Error("Die Aufnahme ist leer.");
    let m = 0;
    for (const v of y) m += v;
    m /= y.length;
    let pk = 0;
    for (let i = 0; i < y.length; i++) {
      y[i] -= m;
      pk = Math.max(pk, Math.abs(y[i]));
    }
    const g = Math.min(0.9 / (pk || 1), 12), q = new Int16Array(y.length);
    for (let i = 0; i < y.length; i++) q[i] = clamp16(Math.round(y[i] * g * 32767));
    return wavIma(q, VOICE_FS);
  }
  var VoiceRecorder = class {
    async start() {
      const md2 = navigator.mediaDevices;
      if (!md2 || !md2.getUserMedia) throw new Error("Mikrofon ist hier nicht verfügbar.");
      this.stream = await md2.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 } });
      this.ctx = new AudioContext();
      this.fs = this.ctx.sampleRate;
      this.parts = [];
      this.t0 = performance.now();
      const src = this.ctx.createMediaStreamSource(this.stream);
      this.proc = this.ctx.createScriptProcessor(4096, 1, 1);
      this.proc.onaudioprocess = (e) => this.parts.push(Float32Array.from(e.inputBuffer.getChannelData(0)));
      const mute = this.ctx.createGain();
      mute.gain.value = 0;
      src.connect(this.proc);
      this.proc.connect(mute);
      mute.connect(this.ctx.destination);
      if (this.ctx.state === "suspended") await this.ctx.resume().catch(() => {
      });
    }
    seconds() {
      return this.t0 ? (performance.now() - this.t0) / 1e3 : 0;
    }
    _close() {
      try {
        this.proc && (this.proc.onaudioprocess = null);
      } catch {
      }
      try {
        this.stream && this.stream.getTracks().forEach((t) => t.stop());
      } catch {
      }
      try {
        this.ctx && this.ctx.close();
      } catch {
      }
    }
    /** -> WAV-Bytes oder null (zu kurz) */
    stop() {
      this._close();
      const n = this.parts.reduce((a, p) => a + p.length, 0);
      if (n < 0.3 * this.fs) return null;
      const x = new Float32Array(n);
      let i = 0;
      for (const p of this.parts) {
        x.set(p, i);
        i += p.length;
      }
      this.parts = [];
      return toVoice(x, this.fs);
    }
    cancel() {
      this._close();
      this.parts = [];
    }
  };
  async function playVoice(bytes) {
    const { fs, x } = wavRead(bytes);
    const c = new AudioContext(), y = resample(x, fs, c.sampleRate), buf = c.createBuffer(1, y.length, c.sampleRate);
    buf.copyToChannel(Float32Array.from(y), 0);
    const s = c.createBufferSource();
    s.buffer = buf;
    s.connect(c.destination);
    if (c.state === "suspended") await c.resume().catch(() => {
    });
    s.onended = () => {
      try {
        c.close();
      } catch {
      }
    };
    s.start();
    return y.length / c.sampleRate;
  }

  // src/looptest.js
  var TONES = [700, 1100, 1700, 2600];
  var PRE = 0.3;
  var SEG2 = 0.4;
  var POST2 = 0.3;
  var RAMP = 0.01;
  var AMP = 10 ** (-12 / 20);
  function signal(fs) {
    const nPre = Math.floor(PRE * fs), nSeg = Math.floor(SEG2 * fs), nPost = Math.floor(POST2 * fs), nR = Math.max(1, Math.floor(RAMP * fs));
    const out = new Float32Array(nPre + 4 * nSeg + nPost);
    let k = nPre;
    for (const f of TONES) {
      const w = 2 * Math.PI * f / fs;
      for (let i = 0; i < nSeg; i++) out[k++] = AMP * Math.min(1, i / nR, (nSeg - 1 - i) / nR) * Math.sin(w * i);
    }
    return out;
  }
  function goertzel(x, start, n, f, fs) {
    const w = 2 * Math.PI * f / fs, c = 2 * Math.cos(w);
    let s1 = 0, s2 = 0;
    for (let i = start; i < start + n; i++) {
      const s0 = x[i] + c * s1 - s2;
      s2 = s1;
      s1 = s0;
    }
    return Math.max(s1 * s1 + s2 * s2 - c * s1 * s2, 1e-30) / (n * n);
  }
  var db = (p) => 10 * Math.log10(Math.max(p, 1e-30));
  var r1 = (v) => Math.round(v * 10) / 10;
  function analyze(x, fs) {
    const n = x.length;
    const res = { ok: false, stufe: "nichts", pegel_db: -120, spitze_db: -120, snr_db: 0, verzoegerung_ms: null, gang_db: 0, tipps: [] };
    if (n < Math.floor(0.5 * fs)) {
      res.tipps.push("Aufnahme zu kurz.");
      return res;
    }
    let peak = 0;
    for (let i = 0; i < n; i++) peak = Math.max(peak, Math.abs(x[i]));
    peak = peak || 1e-9;
    res.spitze_db = r1(20 * Math.log10(peak));
    const win2 = Math.max(1, Math.floor(0.01 * fs)), en = [];
    for (let i = 0; i < n - win2; i += win2) en.push(goertzel(x, i, win2, TONES[0], fs));
    if (!en.length) {
      res.tipps.push("Aufnahme zu kurz.");
      return res;
    }
    const floor = [...en].sort((a, b) => a - b)[Math.floor(en.length / 2)];
    const thr = Math.max(10 ** (-75 / 10), floor * 10 ** 1.2);
    let onset = null;
    for (let k = 0; k + 2 < en.length; k++) if (en[k] > thr && en[k + 1] > thr && en[k + 2] > thr) {
      onset = k;
      break;
    }
    const seg = Math.floor(SEG2 * fs);
    if (onset === null || peak < 10 ** (-60 / 20)) {
      res.tipps.push(
        "Nichts empfangen: „Hören von“ ist nicht das Gegenstück zu „Senden an“ (bei VB-CABLE: Senden an „CABLE Input“, Hören von „CABLE Output“) oder das Kabel ist nicht installiert.",
        "Windows: Einstellungen → Datenschutz → Mikrofon: Zugriff für Apps erlauben."
      );
      return res;
    }
    const start = onset * win2;
    res.verzoegerung_ms = Math.round(Math.max(0, start / fs - PRE) * 1e3);
    if (start + 4 * seg > n) {
      res.tipps.push("Aufnahme endet zu früh (Verzögerung zu groß?).");
      return res;
    }
    const snrs = [], levels = [], m = Math.floor(seg * 0.6), off = Math.floor(seg * 0.2);
    TONES.forEach((f, k) => {
      const s0 = start + k * seg + off, p = goertzel(x, s0, m, f, fs);
      const other = TONES.filter((g) => g !== f).reduce((a, g) => a + goertzel(x, s0, m, g, fs), 0) / 3;
      let tot = 0;
      for (let i = s0; i < s0 + m; i++) tot += x[i] * x[i];
      tot /= m;
      const noise = Math.max(other, tot - 2 * p, 1e-12);
      snrs.push(Math.max(-30, db(2 * p / noise)));
      levels.push(db(2 * p));
    });
    let rms2 = 0;
    for (let i = start; i < start + 4 * seg; i++) rms2 += x[i] * x[i];
    rms2 /= 4 * seg;
    res.pegel_db = r1(db(rms2));
    res.snr_db = r1(Math.min(...snrs));
    res.gang_db = r1(Math.max(...levels) - Math.min(...levels));
    if (res.spitze_db > -0.5) res.tipps.push("Übersteuert: Pegel am Ausgang oder Eingang verringern.");
    if (res.pegel_db < -45) res.tipps.push("Sehr leise: Lautstärke von „Senden an“ und Aufnahmepegel von „Hören von“ (Windows-Sound) erhöhen.");
    if (res.gang_db > 12) res.tipps.push("Töne sehr ungleich laut: Klangverbesserungen/Equalizer am Gerät ausschalten (Windows-Sound → Eigenschaften → Erweitert).");
    if (res.snr_db < 15) res.tipps.push("Viel Störung: Rauschunterdrückung/Echo-Unterdrückung aus, keine anderen Programme auf diesem Kabel.");
    res.stufe = res.snr_db >= 30 && res.pegel_db >= -40 && res.spitze_db <= -0.5 ? "gut" : res.snr_db >= 15 ? "mittel" : "schlecht";
    res.ok = res.stufe === "gut" || res.stufe === "mittel";
    return res;
  }
  var LABELS = { gut: "Gut", mittel: "Mittel", schlecht: "Schlecht" };
  function summary(r, T2 = (s) => s) {
    if (r.stufe === "nichts") return T2("✗ Schleifentest: nichts empfangen.");
    const icon = { gut: "✓", mittel: "◐", schlecht: "✗" }[r.stufe];
    return T2(`${icon} Schleifentest: ${T2(LABELS[r.stufe])} – Pegel ${Math.round(r.pegel_db)} dBFS, Störabstand ${Math.round(r.snr_db)} dB, Verzögerung ${r.verzoegerung_ms} ms.`);
  }
  async function runWebAudio(outId, inId) {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: { deviceId: inId ? { exact: inId } : void 0, echoCancellation: false, noiseSuppression: false, autoGainControl: false, channelCount: 1 } });
    const ctx = new AudioContext({ latencyHint: "interactive" });
    try {
      if (outId && ctx.setSinkId) await ctx.setSinkId(outId);
      const fs = ctx.sampleRate, sig = signal(fs);
      const src = ctx.createMediaStreamSource(stream), proc = ctx.createScriptProcessor(4096, 1, 1), chunks = [];
      proc.onaudioprocess = (e) => chunks.push(new Float32Array(e.inputBuffer.getChannelData(0)));
      const sink = ctx.createGain();
      sink.gain.value = 0;
      src.connect(proc);
      proc.connect(sink);
      sink.connect(ctx.destination);
      const buf = ctx.createBuffer(1, sig.length, fs);
      buf.copyToChannel(sig, 0);
      const play = ctx.createBufferSource();
      play.buffer = buf;
      play.connect(ctx.destination);
      await new Promise((r) => setTimeout(r, 150));
      const before = chunks.reduce((a, c) => a + c.length, 0);
      play.start();
      await new Promise((r) => setTimeout(r, (sig.length / fs + 0.9) * 1e3));
      proc.disconnect();
      src.disconnect();
      const len = chunks.reduce((a, c) => a + c.length, 0), rec = new Float32Array(len);
      let k = 0;
      for (const c of chunks) {
        rec.set(c, k);
        k += c.length;
      }
      const res = analyze(rec, fs);
      if (res.verzoegerung_ms != null) res.verzoegerung_ms = Math.max(0, Math.round(res.verzoegerung_ms - before / fs * 1e3));
      return res;
    } finally {
      stream.getTracks().forEach((t) => t.stop());
      ctx.close().catch(() => {
      });
    }
  }

  // src/liveui.js
  var STUFEN = [["chat", "Discord / Sprach-Chat (Opus) – Standard"], ["fm", "Kabel ohne Codec (direkt, breit)"], ["walkie", "Walkie-Talkie"], ["frei", "frei (alle Stufen)"]];
  var LOOPBACK = /stereo ?mix|stereomix|what u hear|loopback|hi-?fi cable output|cable-[ab] output|voicemeeter out|aux output/i;
  var LiveAudio = class {
    constructor(onBlock) {
      this.onBlock = onBlock;
      this.acc = [];
      this.accN = 0;
      this.nextT = 0;
      this.playing = 0;
    }
    async start(inId, outId) {
      const md2 = navigator.mediaDevices;
      if (!md2 || !md2.getUserMedia) throw new Error("Audio-Eingang ist hier nicht verfügbar.");
      try {
        this.stream = await md2.getUserMedia({ audio: { deviceId: inId ? { exact: inId } : void 0, echoCancellation: false, noiseSuppression: false, autoGainControl: false, channelCount: 1 } });
      } catch (e) {
        throw new Error(`Kein Zugriff auf den Eingang (${e.name || e.message}). Discord/Windows muss dem Plugin das Aufnahmegerät erlauben.`);
      }
      this.inCtx = new AudioContext();
      this.fs = this.inCtx.sampleRate;
      const src = this.inCtx.createMediaStreamSource(this.stream);
      this.proc = this.inCtx.createScriptProcessor(4096, 1, 1);
      const blk = Math.floor(0.1 * this.fs);
      this.proc.onaudioprocess = (e) => {
        this.acc.push(Float32Array.from(e.inputBuffer.getChannelData(0)));
        this.accN += e.inputBuffer.length;
        if (this.accN >= blk) {
          const o = new Float32Array(this.accN);
          let i = 0;
          for (const a of this.acc) {
            o.set(a, i);
            i += a.length;
          }
          this.acc = [];
          this.accN = 0;
          this.onBlock(o);
        }
      };
      const mute = this.inCtx.createGain();
      mute.gain.value = 0;
      src.connect(this.proc);
      this.proc.connect(mute);
      mute.connect(this.inCtx.destination);
      this.outCtx = new AudioContext({ sampleRate: this.fs });
      this.sinkOk = true;
      if (outId) {
        try {
          if (typeof this.outCtx.setSinkId === "function") await this.outCtx.setSinkId(outId);
          else {
            const dest = this.outCtx.createMediaStreamDestination();
            this.dest = dest;
            this.el = new Audio();
            this.el.srcObject = dest.stream;
            await this.el.setSinkId(outId);
            await this.el.play();
          }
        } catch (e) {
          this.sinkOk = false;
          throw new Error(`Ausgang „Senden an“ ließ sich nicht wählen (${e.name || e.message}).`);
        }
      }
      if (this.inCtx.state === "suspended") await this.inCtx.resume().catch(() => {
      });
      if (this.outCtx.state === "suspended") await this.outCtx.resume().catch(() => {
      });
      return this.fs;
    }
    play(f32) {
      const c = this.outCtx;
      if (!c) return;
      const buf = c.createBuffer(1, f32.length, this.fs);
      buf.copyToChannel(f32, 0);
      const s = c.createBufferSource();
      s.buffer = buf;
      s.connect(this.dest || c.destination);
      const t = Math.max(c.currentTime + 0.05, this.nextT) + 0.15;
      s.start(t);
      this.nextT = t + buf.duration + 0.15;
      this.playing++;
      s.onended = () => {
        this.playing--;
      };
    }
    stop() {
      try {
        this.proc && (this.proc.onaudioprocess = null);
      } catch {
      }
      try {
        this.stream && this.stream.getTracks().forEach((t) => t.stop());
      } catch {
      }
      for (const c of [this.inCtx, this.outCtx]) try {
        c && c.close();
      } catch {
      }
      try {
        this.el && this.el.pause();
      } catch {
      }
      Object.assign(this, { stream: null, inCtx: null, outCtx: null, proc: null, el: null, dest: null });
    }
  };
  async function listDevices() {
    const md2 = navigator.mediaDevices;
    if (!md2 || !md2.enumerateDevices) return { ins: [], outs: [] };
    let ds = await md2.enumerateDevices();
    if (!ds.some((d) => d.label)) {
      try {
        const s = await md2.getUserMedia({ audio: true });
        s.getTracks().forEach((t) => t.stop());
        ds = await md2.enumerateDevices();
      } catch {
      }
    }
    const clean = (k) => ds.filter((d) => d.kind === k && d.deviceId && d.deviceId !== "communications").map((d) => ({ id: d.deviceId === "default" ? "" : d.deviceId, label: d.label || (k === "audioinput" ? "Eingang" : "Ausgang") }));
    return { ins: clean("audioinput"), outs: clean("audiooutput") };
  }
  function createLiveUI(ctx) {
    const { h: h2, toast } = ctx;
    let engine = null, audio = null, win2 = null, running = false, st = { zustand: "aus" }, level = -100, logEl = null, sasBox = null, kennung = "";
    const S = new Proxy({}, { get: (_, k) => ctx.getSettings()[k], set: (_, k, v) => {
      ctx.getSettings()[k] = v;
      return true;
    } });
    function log(text, cls = "") {
      if (!logEl) return;
      const t = (/* @__PURE__ */ new Date()).toTimeString().slice(0, 8);
      logEl.append(h2("div", { class: "trpf-ll " + cls }, h2("span", { class: "trpf-lt" }, t + " "), text));
      while (logEl.childNodes.length > 300) logEl.firstChild.remove();
      logEl.scrollTop = logEl.scrollHeight;
    }
    function onLive(m) {
      if (m[0] === "tx") {
        if (audio) audio.play(m[1]);
        log("⇢ " + m[2], "trpf-sys");
        return;
      }
      const [, kind, d] = m;
      if (kind === "pegel") {
        level = d.db;
        st = d.status;
        if (running && st && st.zustand === "verbunden") {
          const t = Date.now();
          hist.push([t, st.snr_db, st.kbps]);
          while (hist.length > 240) hist.shift();
        }
        if (d.konst) konst = d.konst;
        drawStatus();
        return;
      }
      if (kind === "link_fortschritt") {
        progress(d);
        return;
      }
      if (kind === "log") {
        log(String(d), "trpf-sys");
        return;
      }
      if (kind === "link") {
        st = { ...st, zustand: d.zustand };
        log(d.text, "trpf-sys");
        drawStatus();
        if (d.zustand === "verbunden" || d.zustand === "getrennt") drawControls();
        return;
      }
      if (kind === "link_text") {
        log(h2("b", {}, "Gegenstelle: "), "trpf-in");
        logEl.lastChild.append(d.text);
        notify("📡 " + d.text);
        return;
      }
      if (kind === "funk_text") {
        log(h2("b", {}, `Live-Funk (S${d.stage} · ${d.kr}): `), "trpf-in");
        logEl.lastChild.append(d.text);
        notify("📡 " + d.text);
        return;
      }
      if (kind === "link_datei" || kind === "funk_datei") {
        const a = h2("a", { href: "#", onclick: (e) => {
          e.preventDefault();
          ctx.download(d.data, d.name);
        } }, `💾 ${d.name} (${d.data.length} Byte) speichern`);
        if (isVoice(d.name)) {
          const again = h2("a", { href: "#", onclick: (e) => {
            e.preventDefault();
            playVoice(d.data).catch(() => {
            });
          } }, "▶ nochmal");
          log(h2("span", {}, "🔊 Sprachnachricht der Gegenstelle – ", again, " · ", a), "trpf-in");
          notify("🔊 Sprachnachricht");
          playVoice(d.data).catch((e) => log("⚠ Sprachnachricht ließ sich nicht abspielen: " + e.message, "trpf-err"));
          return;
        }
        log(h2("span", {}, "Datei empfangen: ", a), "trpf-in");
        notify("📡 Datei " + d.name);
        return;
      }
      if (kind === "link_gesendet") {
        log(`✓ angekommen: ${d.art === "text" ? "Nachricht" : d.name}`, "trpf-ok");
        return;
      }
      if (kind === "link_tempo") {
        log(`Tempo jetzt: ${d.kbps.toFixed(1).replace(".", ",")} kbit/s` + (d.stufe ? ` (Stufe ${d.stufe})` : ""), "trpf-sys");
        return;
      }
      if (kind === "link_test") {
        log(`Qualitätstest: ich sende jetzt mit ${d.kbps.toFixed(1).replace(".", ",")} kbit/s.`, "trpf-ok");
        return;
      }
      if (kind === "link_sas") {
        showSas(d);
        return;
      }
      if (kind === "link_abgebrochen") {
        log(`Abgebrochen: ${d.name || "Nachricht"}`, "trpf-sys");
        return;
      }
    }
    function notify(text) {
      if (!win2 || win2.style.display === "none") toast(text.slice(0, 160), false, 6e3);
    }
    function showSas(d) {
      if (!sasBox) return;
      sasBox.replaceChildren(
        h2(
          "div",
          { class: "trpf-warn" },
          `Vergleichscode: `,
          h2("b", { style: "font-size:18px;letter-spacing:2px" }, d.code),
          ` – auf beiden Seiten gleich? (${d.pq ? `X25519 + ML-KEM-${d.kem || 768}` : "X25519"})`
        ),
        h2("button", { class: "pri", onclick: async () => {
          const name = `Tausch ${d.kennung} (${(/* @__PURE__ */ new Date()).toLocaleDateString("de-DE")})`;
          try {
            await ctx.addKeyring({ name, s1_master: d.bund[0], s2_master: d.bund[1], s3_master: d.bund[2], s3_zusatzschluessel: d.bund[3], kalender: null });
            toast(`Gespeichert als Schlüsselbund „${name}“ – beim nächsten Mal ohne Code.`);
            sasBox.replaceChildren();
          } catch (e) {
            toast(e.message, true);
          }
        } }, "Code stimmt – Schlüsselbund merken"),
        h2("button", { class: "bad", onclick: () => {
          engine.direct("live_disconnect");
          sasBox.replaceChildren();
          toast("Getrennt (Code stimmte nicht).");
        } }, "Code stimmt nicht – trennen")
      );
    }
    let statusEl = null, ctrlEl = null, meterEl = null, sigEl = null, xferEl = null, detailsOpen = false, konst = null;
    const hist = [], xfers = /* @__PURE__ */ new Map();
    const light = (snr) => snr == null ? ["⚪", "noch kein Messwert"] : snr >= 15 ? ["🟢", "gut"] : snr >= 8 ? ["🟡", "mittel"] : ["🔴", "schwach"];
    function spark(vals, w, hgt, col, lo, hi) {
      const v = vals.filter((x) => x != null && Number.isFinite(x));
      if (v.length < 2) return h2("span", { class: "trpf-note" }, "–");
      lo = lo ?? Math.min(...v);
      hi = hi ?? Math.max(...v);
      if (hi - lo < 1e-9) hi = lo + 1;
      const pts = v.map((x, i) => `${(i / (v.length - 1) * w).toFixed(1)},${(hgt - (x - lo) / (hi - lo) * hgt).toFixed(1)}`).join(" ");
      const NS = "http://www.w3.org/2000/svg", svg = document.createElementNS(NS, "svg"), pl = document.createElementNS(NS, "polyline");
      svg.setAttribute("width", w);
      svg.setAttribute("height", hgt);
      svg.setAttribute("class", "trpf-spark");
      pl.setAttribute("points", pts);
      pl.setAttribute("fill", "none");
      pl.setAttribute("stroke", col);
      pl.setAttribute("stroke-width", "1.5");
      svg.append(pl);
      return svg;
    }
    function constellation(k) {
      const c = h2("canvas", { width: 120, height: 120, class: "trpf-const", title: `Konstellation (${1 << (k ? k.b : 0)}-QAM, entzerrt)` });
      const g = c.getContext && c.getContext("2d");
      if (!g || !k || !k.pts) return c;
      g.fillStyle = "#1e1f22";
      g.fillRect(0, 0, 120, 120);
      g.strokeStyle = "#444";
      g.beginPath();
      g.moveTo(60, 0);
      g.lineTo(60, 120);
      g.moveTo(0, 60);
      g.lineTo(120, 60);
      g.stroke();
      let m = 1e-9;
      for (const x of k.pts) m = Math.max(m, Math.abs(x));
      g.fillStyle = "#5865f2";
      for (let i = 0; i < k.pts.length; i += 2) g.fillRect(60 + k.pts[i] / m * 54 - 1, 60 - k.pts[i + 1] / m * 54 - 1, 2, 2);
      return c;
    }
    function drawSignal() {
      if (!sigEl) return;
      sigEl.replaceChildren();
      if (!running || !st || st.zustand !== "verbunden") return;
      const [dot, word] = light(st.snr_db);
      sigEl.append(
        h2("span", { class: "trpf-sig", title: "Signalqualität" }, `${dot} Signal ${word}` + (st.reserve != null ? ` · Reserve ${Number(st.reserve).toFixed(1).replace(".", ",")} dB` : "")),
        h2("button", { class: "trpf-mini", onclick: () => {
          detailsOpen = !detailsOpen;
          drawSignal();
        } }, detailsOpen ? "▾ weniger" : "▸ Details")
      );
      if (detailsOpen) sigEl.append(h2(
        "div",
        { class: "trpf-sigd" },
        h2("div", {}, h2("div", { class: "trpf-note" }, "SNR (dB)"), spark(hist.map((x) => x[1]), 150, 40, "#3ba55d")),
        h2("div", {}, h2("div", { class: "trpf-note" }, "Tempo (kbit/s)"), spark(hist.map((x) => x[2]), 150, 40, "#faa61a", 0)),
        h2("div", {}, h2("div", { class: "trpf-note" }, "Konstellation"), constellation(konst))
      ));
    }
    const fmtB = (n) => n >= 1 << 20 ? (n / 1048576).toFixed(1).replace(".", ",") + " MB" : n >= 1024 ? Math.round(n / 1024) + " KB" : n + " B";
    const fmtT = (s) => !Number.isFinite(s) ? "…" : s >= 3600 ? `${Math.floor(s / 3600)} h ${Math.round(s % 3600 / 60)} min` : s >= 60 ? `${Math.floor(s / 60)} min ${Math.round(s % 60)} s` : `${Math.max(1, Math.round(s))} s`;
    function progress(d) {
      const key3 = d.richtung + ":" + d.tid, now = Date.now();
      let x = xfers.get(key3);
      if (!x) {
        x = { ...d, t0: now, pts: [[now, 0]] };
        xfers.set(key3, x);
      }
      Object.assign(x, d);
      x.pts.push([now, d.fertig]);
      if (x.pts.length > 120) x.pts.splice(1, 1);
      if (d.gesamt && d.fertig >= d.gesamt && !x.done) {
        x.done = now;
        const what = d.name || (d.art === "text" ? "Nachricht" : "Datei");
        const msg = `📡 ${d.richtung === "ein" ? "Empfangen" : "Gesendet"}: ${what} (${fmtB(d.groesse || 0)}, ${fmtT((now - x.t0) / 1e3)})`;
        notify(msg);
        try {
          if (typeof Notification !== "undefined" && Notification.permission === "granted" && document.hidden) new Notification("Tropfen Live-Link", { body: msg });
        } catch {
        }
        setTimeout(() => {
          xfers.delete(key3);
          drawXfers();
        }, 8e3);
      }
      drawXfers();
    }
    function drawXfers() {
      if (!xferEl) return;
      xferEl.replaceChildren();
      for (const x of xfers.values()) {
        const pct = x.gesamt ? Math.min(100, x.fertig / x.gesamt * 100) : 0, size = x.groesse || 0;
        const p = x.pts, a = p[Math.max(0, p.length - 8)], b = p[p.length - 1];
        const rate = b[0] > a[0] ? (b[1] - a[1]) / (b[0] - a[0]) * 1e3 : 0;
        const bps = x.gesamt ? rate * size / x.gesamt : 0, eta = rate > 0 ? (x.gesamt - x.fertig) / rate : Infinity;
        const speeds = [];
        for (let i = 1; i < p.length; i++) speeds.push(p[i][0] > p[i - 1][0] ? (p[i][1] - p[i - 1][1]) / (p[i][0] - p[i - 1][0]) * 1e3 * (x.gesamt ? size / x.gesamt : 0) : null);
        xferEl.append(h2(
          "div",
          { class: "trpf-xf" },
          h2(
            "div",
            { class: "trpf-xfh" },
            `${x.richtung === "ein" ? "⇣" : "⇡"} ${x.name || (x.art === "text" ? "Nachricht" : "Datei")}`,
            h2("span", {}, x.done ? "✓ fertig" : `${Math.floor(pct)} % · ${fmtB(Math.round(size * pct / 100))}/${fmtB(size)} · ${fmtB(Math.round(bps))}/s · noch ${fmtT(eta)}`)
          ),
          h2("div", { class: "trpf-bar" }, h2("div", { style: `width:${pct}%` })),
          spark(speeds, 300, 18, "#7983f5", 0)
        ));
      }
    }
    function drawStatus() {
      if (!statusEl) return;
      const z = running ? st.zustand || "frei" : "aus";
      const names = { aus: "aus", frei: "hört zu (nicht verbunden)", ruft: "ruft …", antwortet: "antwortet …", verbindet: "verbindet …", verbunden: "verbunden ✓", getrennt: "getrennt" };
      let t = `● ${names[z] || z}`;
      if (running && st.zustand === "verbunden") t += ` · ${String((st.kbps || 0).toFixed(1)).replace(".", ",")} kbit/s` + (st.snr_db != null ? ` · SNR ${Math.round(st.snr_db)} dB` : "") + (st.duplex ? " · Vollduplex" : "");
      statusEl.textContent = ctx.t ? ctx.t(t) : t;
      statusEl.className = "trpf-ls " + (z === "verbunden" ? "ok" : running ? "on" : "");
      drawSignal();
      if (meterEl) {
        const p = Math.max(0, Math.min(100, (level + 70) / 70 * 100));
        meterEl.style.width = p + "%";
        meterEl.title = ctx.t ? ctx.t(`Eingang ${Math.round(level)} dBFS`) : `Eingang ${Math.round(level)} dBFS`;
      }
    }
    function drawControls() {
      if (!ctrlEl) return;
      ctrlEl.replaceChildren();
      if (!running) return;
      const conn = st.zustand === "verbunden", busy = ["ruft", "antwortet", "verbindet"].includes(st.zustand);
      ctrlEl.append(
        conn || busy ? h2("button", { onclick: () => engine.direct("live_disconnect") }, "Trennen") : h2("button", { class: "pri", onclick: () => engine.direct("live_connect") }, "Verbinden"),
        h2("button", { disabled: !conn, onclick: () => engine.direct("live_test") }, "Qualitätstest"),
        h2("button", { class: "bad", onclick: stop }, "■ Stop")
      );
    }
    async function start(sel) {
      const kr = ctx.krById(sel.kr) || ctx.allKeyrings()[0];
      try {
        engine = new Engine();
        if (await engine.start() !== "worker") throw new Error("Live-Link braucht einen eigenen Rechen-Thread (Web Worker) – den erlaubt diese Discord-Version nicht.");
        engine.onLive = onLive;
        audio = new LiveAudio((blk) => engine.post("live_audio", [blk], [blk.buffer]));
        const fs = await audio.start(sel.inId, sel.outId);
        const r = await engine.direct("live_start", { fs, kr: strip(kr), krs: ctx.allKeyrings().map(strip), public: kr.id === "std", kex: sel.kex, stufen: sel.stufen, duplex: false, stage: ctx.stage(), txCr: sel.cr || "auto", rxCr: sel.cr || "auto" });
        kennung = r.kennung;
        running = true;
        st = { zustand: "frei" };
        if (S.liveAutoDiscord !== false) setupDiscord(true);
        log(`Live an – ${fs} Hz, Schlüsselbund „${kr.name}“ (Kennung ${kennung}). Andere Seite: auch Live an, dann „Verbinden“.`, "trpf-ok");
        if (!audio.sinkOk) log("⚠ Ausgang nicht gewählt – Ton geht an den Standard-Lautsprecher.", "trpf-err");
        if (kr.id === "std") log("⚠ Standard-Schlüsselbund ist öffentlich – für Geheimes eigenen Bund wählen oder Schlüsseltausch erlauben.", "trpf-err");
      } catch (e) {
        log("⚠ " + e.message, "trpf-err");
        toast("Live-Link: " + e.message, true, 8e3);
        await stop();
      }
      drawSetup();
      drawStatus();
      drawControls();
    }
    async function stop() {
      if (engine && running) {
        try {
          await engine.direct("live_disconnect");
          await new Promise((r) => setTimeout(r, 300));
        } catch {
        }
      }
      running = false;
      try {
        restoreDiscord();
      } catch {
      }
      try {
        audio && audio.stop();
      } catch {
      }
      try {
        engine && engine.stop();
      } catch {
      }
      audio = null;
      engine = null;
      st = { zustand: "aus" };
      drawSetup();
      drawStatus();
      drawControls();
    }
    const strip = (k) => ({ id: k.id, name: k.name, s1_master: k.s1_master, s2_master: k.s2_master, s3_master: k.s3_master, s3_zusatzschluessel: k.s3_zusatzschluessel || "", kalender: k.kalender || null, fingerabdruck: k.fingerabdruck || "" });
    let setupEl = null;
    async function drawSetup() {
      if (!setupEl) return;
      setupEl.replaceChildren();
      if (running) return;
      const krSel = h2("select", {}, ctx.allKeyrings().map((k) => h2("option", { value: k.id, selected: (S.liveKr || (ctx.chanKr(ctx.curCid()) || {}).id) === k.id }, k.name)));
      const inSel = h2("select", {}, h2("option", { value: "" }, "Standard-Aufnahmegerät")), outSel = h2("select", {}, h2("option", { value: "" }, "Standard-Wiedergabegerät"));
      const stSel = h2("select", {}, STUFEN.map(([v, t]) => h2("option", { value: v, selected: (S.liveStufen || "chat") === v }, t)));
      const CRS = [["auto", "Auto (misst selbst)"], ["4", "1/3 (am robustesten)"], ["0", "1/2 (Standard)"], ["1", "2/3"], ["2", "3/4"], ["3", "5/6"]];
      const crSel = h2("select", {}, CRS.map(([v, t]) => h2("option", { value: v, selected: String(S.liveCr ?? "auto") === v }, t)));
      const kex = h2("input", { type: "checkbox", checked: S.liveKex !== false });
      const autoD = h2("input", { type: "checkbox", checked: S.liveAutoDiscord !== false, onchange: () => {
        S.liveAutoDiscord = autoD.checked;
        ctx.saveSettings();
      } });
      setupEl.append(
        h2("label", {}, "Schlüsselbund:", krSel),
        h2("label", {}, "Senden an (virtuelles Kabel, z. B. „CABLE Input“):", outSel),
        h2("label", {}, "Hören von (was Discord abspielt, z. B. „Stereomix“ oder ein zweites Kabel):", inSel),
        h2("label", {}, "Strecke:", stSel),
        h2("label", {}, "Fehlerschutz (beide Richtungen):", crSel),
        h2("label", {}, kex, " Schlüssel beim Verbinden tauschen, wenn die Gegenstelle einen anderen Bund hat"),
        h2("label", {}, autoD, " Discord-Audiofilter beim Start automatisch aus und beim Stopp wieder an"),
        h2("button", { class: "pri", onclick: () => {
          Object.assign(S, { liveKr: krSel.value, liveIn: inSel.value, liveOut: outSel.value, liveStufen: stSel.value, liveKex: kex.checked, liveCr: crSel.value });
          ctx.saveSettings();
          start({ kr: krSel.value, inId: inSel.value, outId: outSel.value, stufen: stSel.value, kex: kex.checked, cr: crSel.value });
        } }, "▶ Live starten"),
        h2("button", { onclick: () => setupDiscord() }, "Discord-Sprache dafür einstellen"),
        h2("button", { onclick: () => wizard() }, "🧭 Einrichtungshilfe (Schleifentest)")
      );
      const wiz = h2("div", {});
      setupEl.append(wiz);
      async function wizard() {
        const chk = h2("select", {}), res = h2("div", { class: "trpf-note" }), go = h2("button", { class: "pri" }, "▶ Schleifentest");
        wiz.replaceChildren(
          h2("div", { class: "trpf-note" }, "„Senden an“ wie oben. „Prüfen über“: wo das Gesendete wieder ankommt – beim virtuellen Kabel „CABLE Output“. Tropfen spielt 2 Sekunden Prüftöne und hört mit (gleicher Test wie in der Tropfen-App)."),
          h2("label", {}, "Prüfen über:", chk),
          go,
          res
        );
        try {
          const { ins } = await listDevices();
          for (const d of ins) chk.append(h2("option", { value: d.id, selected: /cable output|blackhole/i.test(d.label) }, d.label));
        } catch {
        }
        go.onclick = async () => {
          go.disabled = true;
          res.textContent = ctx.t ? ctx.t("Prüftöne laufen …") : "Prüftöne laufen …";
          try {
            const r = await runWebAudio(outSel.value, chk.value);
            const T2 = ctx.t || ((x) => x);
            res.replaceChildren(h2("b", {}, document.createTextNode(summary(r, T2))), ...r.tipps.map((x) => h2("div", {}, "• " + T2(x))));
            if (r.ok) {
              S.liveOut = outSel.value;
              ctx.saveSettings();
            }
          } catch (e) {
            res.textContent = (ctx.t ? ctx.t("Schleifentest nicht möglich: {0}") : "Schleifentest nicht möglich: {0}").replace("{0}", e.message);
          } finally {
            go.disabled = false;
          }
        };
      }
      try {
        const { ins, outs } = await listDevices();
        for (const d of outs) outSel.append(h2("option", { value: d.id, selected: S.liveOut ? S.liveOut === d.id : /cable input/i.test(d.label) }, d.label));
        for (const d of ins) inSel.append(h2("option", { value: d.id, selected: S.liveIn ? S.liveIn === d.id : LOOPBACK.test(d.label) }, d.label));
        if (!outs.some((d) => /cable input|voicemeeter in|hi-?fi cable input/i.test(d.label)))
          setupEl.append(h2("div", { class: "trpf-warn" }, "Kein virtuelles Kabel gefunden. Am PC: in der Tropfen-App „Als Spiel-Mikrofon…“ (installiert VB-CABLE) – oder VB-CABLE von vb-audio.com."));
      } catch {
      }
    }
    const FILTERS = [["EchoCancellation", "Echounterdrückung aus"], ["NoiseSuppression", "Rauschunterdrückung aus"], ["NoiseCancellation", "Krisp aus"], ["AutomaticGainControl", "automatische Verstärkung aus"]];
    let saved = null;
    function snapshotDiscord() {
      const M = ctx.host.mediaEngineStore && ctx.host.mediaEngineStore();
      if (!M) return null;
      const snap = {};
      for (const [n] of FILTERS) {
        const g = M["get" + n];
        if (typeof g === "function") {
          try {
            snap[n] = !!g.call(M);
          } catch {
          }
        }
      }
      try {
        if (typeof M.getInputDeviceId === "function") snap.input = M.getInputDeviceId();
      } catch {
      }
      return snap;
    }
    function restoreDiscord() {
      const A = ctx.host.audioActions && ctx.host.audioActions();
      if (!A || !saved) {
        saved = null;
        return;
      }
      const back = [];
      for (const [n] of FILTERS) if (n in saved && typeof A["set" + n] === "function") {
        try {
          A["set" + n](saved[n]);
          back.push(n);
        } catch {
        }
      }
      if (saved.input && typeof A.setInputDevice === "function") {
        try {
          A.setInputDevice(saved.input);
          back.push("Eingabegerät");
        } catch {
        }
      }
      saved = null;
      if (back.length) log("Discord-Spracheinstellungen wiederhergestellt (wie vor dem Live-Start).", "trpf-sys");
    }
    async function setupDiscord(auto = false) {
      const A = ctx.host.audioActions && ctx.host.audioActions(), M = ctx.host.mediaEngineStore && ctx.host.mediaEngineStore();
      const done = [];
      if (auto && !saved) saved = snapshotDiscord();
      try {
        if (A && M) {
          const ins = Object.values(M.getInputDevices ? M.getInputDevices() : {});
          const cab = ins.find((d) => /cable output/i.test(d.name || ""));
          if (cab && A.setInputDevice) {
            A.setInputDevice(cab.id);
            done.push(`Eingabegerät = ${cab.name}`);
          }
          for (const [n, label] of FILTERS)
            if (typeof A["set" + n] === "function") {
              try {
                A["set" + n](false);
                done.push(label);
              } catch {
              }
            }
        }
      } catch {
      }
      const rest = "Prüfen in Discord → Einstellungen → Sprache & Video: Eingabegerät „CABLE Output“, Eingabemodus Sprachaktivierung mit niedriger, fester Empfindlichkeit, Rauschunterdrückung/Echo/automatische Verstärkung AUS.";
      if (done.length) {
        log("Discord eingestellt: " + done.join(", ") + ". " + rest, "trpf-ok");
        toast("Discord-Sprache eingestellt (" + done.length + " Punkte).", false, 6e3);
      } else {
        log(rest, "trpf-sys");
        toast("Bitte von Hand einstellen – siehe Live-Fenster.", false, 6e3);
      }
    }
    async function send(text, inp) {
      if (!running) return toast("Erst „Live starten“.", true);
      if (!text.trim()) return;
      try {
        const r = await engine.direct("live_text", text);
        if (r) {
          log(h2("span", {}, h2("b", {}, "Ich: "), document.createTextNode(text)), "trpf-out");
          inp.value = "";
          return;
        }
        log(h2("span", {}, h2("b", {}, "Ich (Live-Funk an alle): "), document.createTextNode(text)), "trpf-out");
        inp.value = "";
        const b = await engine.direct("live_broadcast", text, ctx.stage());
        log(`Verschlüsselt (S${ctx.stage()}, ${b.bytes} Byte) – Probe, dann Daten; wer Live an hat, bestätigt.`, "trpf-sys");
      } catch (e) {
        log("⚠ " + e.message, "trpf-err");
      }
    }
    async function sendFile() {
      if (!running) return toast("Erst „Live starten“.", true);
      const i = h2("input", { type: "file", style: "display:none", onchange: async () => {
        const f = i.files[0];
        i.remove();
        if (!f) return;
        const data = new Uint8Array(await f.arrayBuffer());
        try {
          const r = await engine.direct("live_file", f.name, data);
          if (r) log(`Datei ${f.name} (${data.length} Byte) wird über die Verbindung gesendet …`, "trpf-out");
          else {
            const b = await engine.direct("live_broadcast_file", f.name, data, ctx.stage());
            log(`Datei ${f.name} verschlüsselt (${b.bytes} Byte) – Live-Funk an alle …`, "trpf-out");
          }
        } catch (e) {
          log("⚠ " + e.message, "trpf-err");
        }
      } });
      document.body.append(i);
      i.click();
    }
    async function sendBytes(name, data, what) {
      const r = await engine.direct("live_file", name, data);
      if (r) log(`${what} (${data.length} Byte) wird über die Verbindung gesendet …`, "trpf-out");
      else {
        const b = await engine.direct("live_broadcast_file", name, data, ctx.stage());
        log(`${what} verschlüsselt (${b.bytes} Byte) – Live-Funk an alle …`, "trpf-out");
      }
    }
    function voiceKey() {
      const IDLE = "🎙 Sprechen (halten)";
      let rec = null, tDown = 0, hold = false, timer = null, starting = false;
      const btn = h2("button", { title: "Gedrückt halten und sprechen – beim Loslassen geht die Sprachnachricht verschlüsselt raus (kurz antippen: an/aus)" }, IDLE);
      const finish = async () => {
        const r = rec;
        rec = null;
        clearInterval(timer);
        btn.textContent = IDLE;
        btn.classList.remove("bad");
        if (!r) return;
        let wav = null;
        try {
          wav = r.stop();
        } catch (e) {
          log("⚠ Sprachnachricht: " + e.message, "trpf-err");
          return;
        }
        if (!wav) {
          log("Sprachnachricht zu kurz (mindestens ½ Sekunde sprechen) – nichts gesendet.", "trpf-sys");
          return;
        }
        const secs = Math.round((wav.length - 60) * 2 / VOICE_FS);
        try {
          await sendBytes(voiceName(), wav, `🎙 Sprachnachricht (${secs} s)`);
        } catch (e) {
          log("⚠ " + e.message, "trpf-err");
        }
      };
      btn.addEventListener("pointerdown", async (e) => {
        e.preventDefault();
        if (rec) {
          hold = false;
          finish();
          return;
        }
        if (!running) {
          toast("Erst „Live starten“.", true);
          return;
        }
        tDown = performance.now();
        hold = true;
        const r = new VoiceRecorder();
        starting = true;
        try {
          await r.start();
        } catch (err) {
          starting = false;
          log("⚠ Mikrofon: " + (err.message || err.name), "trpf-err");
          return;
        }
        starting = false;
        rec = r;
        btn.classList.add("bad");
        timer = setInterval(() => {
          if (!rec) return;
          const s = rec.seconds();
          btn.textContent = `🔴 ${Math.floor(s)} s – ${hold ? "loslassen = senden" : "antippen = senden"}`;
          if (s >= MAX_VOICE_S) finish();
        }, 250);
      });
      const up = () => {
        if (!rec) {
          if (starting) hold = false;
          return;
        }
        if (hold && performance.now() - tDown >= 600) finish();
        else {
          hold = false;
          btn.textContent = "⏹ Senden (antippen)";
        }
      };
      btn.addEventListener("pointerup", up);
      btn.addEventListener("pointercancel", up);
      return btn;
    }
    function open3() {
      if (win2) {
        win2.style.display = win2.style.display === "none" ? "" : "none";
        return;
      }
      statusEl = h2("span", { class: "trpf-ls" });
      meterEl = h2("div", { class: "trpf-meter-in" });
      ctrlEl = h2("div", {});
      setupEl = h2("div", {});
      sasBox = h2("div", {});
      logEl = h2("div", { class: "trpf-log" });
      sigEl = h2("div", { class: "trpf-sigbox" });
      xferEl = h2("div", {});
      try {
        if (typeof Notification !== "undefined" && Notification.permission === "default") Notification.requestPermission().catch(() => {
        });
      } catch {
      }
      const inp = h2("input", { type: "text", placeholder: "Nachricht (verbunden: an die Gegenstelle · sonst Live-Funk an alle)", onkeydown: (e) => {
        if (e.key === "Enter") {
          e.preventDefault();
          send(inp.value, inp);
        }
      } });
      win2 = h2(
        "div",
        { class: "trpf-live" },
        h2("div", { class: "trpf-lh" }, h2("b", {}, "📡 Tropfen Live-Link"), statusEl, h2("button", { class: "trpf-x", title: "Fenster schließen (Live läuft weiter)", onclick: () => {
          win2.style.display = "none";
        } }, "✕")),
        h2("div", { class: "trpf-meter" }, meterEl),
        sigEl,
        setupEl,
        ctrlEl,
        sasBox,
        xferEl,
        logEl,
        h2("div", { class: "trpf-lrow" }, inp, h2("button", { class: "pri", onclick: () => send(inp.value, inp) }, "Senden"), h2("button", { onclick: sendFile, title: "Datei senden" }, "📎"), voiceKey())
      );
      for (const t of ["keydown", "keyup", "keypress", "input", "beforeinput", "paste", "copy", "cut", "focusin", "focusout"]) win2.addEventListener(t, (e) => e.stopPropagation());
      document.body.append(win2);
      log("Ton-Verbindung wie die Live-Leiste der Tropfen-App: Tropfen sendet in ein virtuelles Kabel (Discord-Mikrofon = „CABLE Output“) und hört, was Discord abspielt. Gegenstelle: Tropfen-App (Live an) oder dieses Plugin.", "trpf-sys");
      drawSetup();
      drawStatus();
      drawControls();
    }
    return { open: open3, stop, get running() {
      return running;
    }, _onLive: onLive, _xfers: xfers };
  }
  var LIVE_CSS = `
.trpf-sigbox{display:flex;flex-wrap:wrap;align-items:center;gap:6px;font-size:12px}
.trpf-sigd{display:flex;gap:10px;flex-wrap:wrap;width:100%} .trpf-const{border-radius:4px}
.trpf-mini{font-size:11px!important;padding:1px 6px!important}
.trpf-xf{margin:4px 0;font-size:12px} .trpf-xfh{display:flex;justify-content:space-between;gap:8px}
.trpf-bar{height:6px;border-radius:3px;background:rgba(255,255,255,.1);overflow:hidden} .trpf-bar>div{height:100%;background:#5865f2;transition:width .3s}
.trpf-spark{display:block}
.trpf-live{position:fixed;right:24px;bottom:84px;z-index:10003;width:min(440px,92vw);max-height:78vh;overflow-y:auto;display:flex;flex-direction:column;gap:6px;padding:12px 14px;border-radius:8px;
 background:var(--modal-background,var(--background-primary,#313338));color:var(--text-normal,#dbdee1);font-size:13px;box-shadow:0 8px 32px rgba(0,0,0,.5)}
.trpf-live label{display:block;margin:3px 0}
.trpf-live select,.trpf-live input[type=text]{box-sizing:border-box;width:100%;padding:5px 7px;border:0;border-radius:4px;background:var(--input-background,var(--background-tertiary,#1e1f22));color:var(--text-normal,#dbdee1);font:inherit}
.trpf-live button{font:inherit;font-size:13px;padding:4px 10px;margin:3px 6px 0 0;border:0;border-radius:4px;cursor:pointer;background:var(--button-secondary-background,#4e5058);color:#fff}
.trpf-live button.pri{background:var(--brand-experiment,var(--brand-500,#5865f2))} .trpf-live button.bad{background:var(--status-danger,#da373c)}
.trpf-live button:disabled{opacity:.45;cursor:default}
.trpf-lh{display:flex;align-items:center;gap:8px} .trpf-lh b{font-size:15px}
.trpf-x{margin-left:auto!important;background:none!important;color:var(--interactive-normal,#b5bac1)!important}
.trpf-ls{font-size:12px;color:var(--text-muted,#949ba4)} .trpf-ls.on{color:var(--text-warning,#f0b232)} .trpf-ls.ok{color:var(--status-positive,#23a55a)}
.trpf-meter{height:4px;border-radius:2px;background:var(--background-tertiary,#1e1f22);overflow:hidden} .trpf-meter-in{height:100%;width:0;background:var(--status-positive,#23a55a);transition:width .2s}
.trpf-log{flex:1 0 auto;min-height:120px;max-height:36vh;overflow:auto;padding:6px;border-radius:4px;background:var(--background-secondary,rgba(0,0,0,.15));user-select:text}
.trpf-ll{margin:2px 0;white-space:pre-wrap;word-break:break-word} .trpf-lt{color:var(--text-muted,#949ba4);font-size:11px}
.trpf-ll.trpf-sys{color:var(--text-muted,#949ba4)} .trpf-ll.trpf-in{color:var(--text-normal,#dbdee1)} .trpf-ll.trpf-out{color:var(--text-link,#00a8fc)}
.trpf-ll.trpf-ok{color:var(--status-positive,#23a55a)} .trpf-ll.trpf-err{color:var(--status-danger,#f23f43)}
.trpf-lrow{display:flex;gap:6px;align-items:center;flex:none;position:sticky;bottom:-12px;padding:6px 0 2px;background:inherit} .trpf-lrow input{flex:1} .trpf-lrow button{margin:0!important}
`;

  // src/syncnet.js
  var FILE_NAME = "tropfen-sync.trps";
  var TE2 = new TextEncoder();
  var TD3 = new TextDecoder();
  var b643 = (b) => {
    let s = "";
    for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode.apply(null, b.subarray(i, i + 32768));
    return btoa(s);
  };
  var unb642 = (s) => Uint8Array.from(atob(s.replace(/\s+/g, "")), (c) => c.charCodeAt(0));
  var Conflict = class extends Error {
    constructor() {
      super("Ein anderes Gerät hat gleichzeitig gespeichert – nochmal …");
    }
  };
  var gh = (t) => ({ Authorization: "Bearer " + t.trim(), Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28" });
  function target(http, z) {
    if (z.art === "gist") {
      let id = (z.gist_id || "").trim();
      return {
        kind: "gist",
        get id() {
          return id;
        },
        async read() {
          if (!id) return [];
          const r = await http("GET", "https://api.github.com/gists/" + id, gh(z.token));
          if (r.status === 404) return [];
          if (r.status !== 200) throw new Error(`GitHub-Gist: Fehler ${r.status} (Token/Gist-ID prüfen).`);
          const f = JSON.parse(TD3.decode(r.body)).files?.[FILE_NAME];
          if (!f) return [];
          if (f.truncated) {
            const x = await http("GET", f.raw_url, { Authorization: "Bearer " + z.token.trim() });
            return x.status === 200 ? [x.body] : [];
          }
          return [TE2.encode(f.content)];
        },
        async write(blob) {
          const body = { files: { [FILE_NAME]: { content: TD3.decode(blob) } } };
          if (!id) Object.assign(body, { description: "Tropfen-Sync (verschlüsselt)", public: false });
          const r = await http(id ? "PATCH" : "POST", "https://api.github.com/gists" + (id ? "/" + id : ""), { ...gh(z.token), "Content-Type": "application/json" }, TE2.encode(JSON.stringify(body)));
          if (r.status !== 200 && r.status !== 201) throw new Error(`GitHub-Gist: Speichern fehlgeschlagen (${r.status}).`);
          if (!id) id = JSON.parse(TD3.decode(r.body)).id;
        }
      };
    }
    if (z.art === "repo") {
      if (!/^[\w.-]+\/[\w.-]+$/.test(z.repo || "")) throw new Error("Repository bitte als „besitzer/name“ angeben.");
      const url = `https://api.github.com/repos/${z.repo}/contents/${FILE_NAME}`;
      let sha = null;
      return {
        kind: "repo",
        async read() {
          const r = await http("GET", url, gh(z.token));
          if (r.status === 404) {
            sha = null;
            return [];
          }
          if (r.status !== 200) throw new Error(`GitHub-Repository: Fehler ${r.status} (Token/Name prüfen).`);
          const o = JSON.parse(TD3.decode(r.body));
          sha = o.sha;
          return [unb642(o.content || "")];
        },
        async write(blob) {
          const body = { message: "Tropfen-Sync", content: b643(blob) };
          if (sha) body.sha = sha;
          const r = await http("PUT", url, { ...gh(z.token), "Content-Type": "application/json" }, TE2.encode(JSON.stringify(body)));
          if (r.status === 409) throw new Conflict();
          if (r.status !== 200 && r.status !== 201) throw new Error(`GitHub-Repository: Speichern fehlgeschlagen (${r.status}).`);
          sha = JSON.parse(TD3.decode(r.body)).content?.sha || null;
        }
      };
    }
    if (z.art === "server") {
      if (!/^https?:\/\//.test(z.url || "")) throw new Error("Server-Adresse muss mit http:// oder https:// beginnen.");
      const auth = z.token ? { Authorization: "Bearer " + z.token.trim() } : {};
      let etag = null;
      return {
        kind: "server",
        async read() {
          const r = await http("GET", z.url, auth);
          if (r.status === 404) {
            etag = "*new";
            return [];
          }
          if (r.status !== 200) throw new Error(`Sync-Server: Fehler ${r.status}.`);
          etag = r.headers.etag || null;
          return [r.body];
        },
        async write(blob) {
          const hd = { ...auth, "Content-Type": "application/octet-stream" };
          if (etag === "*new") hd["If-None-Match"] = "*";
          else if (etag) hd["If-Match"] = etag;
          const r = await http("PUT", z.url, hd, blob);
          if (r.status === 412) throw new Conflict();
          if (![200, 201, 204].includes(r.status)) throw new Error(`Sync-Server: Speichern fehlgeschlagen (${r.status}).`);
          etag = r.headers.etag || null;
        }
      };
    }
    throw new Error("Bitte einen Ablageort wählen.");
  }
  async function syncOnce({ http, engine, cfg, keyrings, dev, pw: pw2 }) {
    const t = target(http, cfg);
    for (let i = 0; i < 3; i++) {
      const blobs = await t.read();
      const r = await engine.call("sync_run", keyrings, dev, blobs, pw2);
      try {
        if (r.upload) await t.write(r.upload);
      } catch (e) {
        if (e instanceof Conflict && i < 2) continue;
        throw e;
      }
      return { ...r, gist_id: t.kind === "gist" ? t.id : void 0, uploaded: !!r.upload };
    }
  }

  // src/i18n.js
  var BUILTIN = {};
  function validLang(d) {
    return !!d && d.format === "tropfen-sprache" && d.texte && typeof d.texte === "object" && typeof (d.sprache || "") === "string";
  }
  var esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  function createT(data) {
    if (!validLang(data)) return Object.assign((s) => s, { lang: "de" });
    const tab = /* @__PURE__ */ new Map(), pat = [], pref = [], cache = /* @__PURE__ */ new Map();
    for (const [k, v] of Object.entries(data.texte)) {
      if (typeof v !== "string" || !v) continue;
      if (/\{\d+\}/.test(k)) {
        try {
          pat.push([new RegExp("^" + esc(k).replace(/\\\{(\d+)\\\}/g, (_, n) => `(?<p${n}>[\\s\\S]+?)`) + "$"), v]);
        } catch {
        }
      } else {
        tab.set(k, v);
        if (k.length >= 4 && (/(: | | – )$/.test(k) || k.endsWith(":"))) pref.push([k, v]);
      }
    }
    pref.sort((a, b) => b[0].length - a[0].length);
    function t(s) {
      if (typeof s !== "string" || !s) return s;
      let r = cache.get(s);
      if (r !== void 0) return r;
      r = tab.get(s);
      if (r === void 0) {
        const core = s.trim();
        if (core !== s && tab.has(core)) {
          const i = s.indexOf(core);
          r = s.slice(0, i) + tab.get(core) + s.slice(i + core.length);
        }
      }
      if (r === void 0) for (const [rx, v] of pat) {
        const m = rx.exec(s);
        if (m) {
          r = v.replace(/\{(\d+)\}/g, (_, n) => {
            const g = m.groups["p" + n] ?? "";
            return g.includes(" ") ? t(g) : g;
          });
          break;
        }
      }
      if (r === void 0) {
        for (const [k, v] of pref) if (s.startsWith(k)) {
          r = v + s.slice(k.length);
          break;
        }
      }
      if (r === void 0 && s.includes("\n")) {
        const parts = s.split("\n");
        if (parts.length <= 40) {
          const tr = parts.map(t);
          if (tr.some((x, i) => x !== parts[i])) r = tr.join("\n");
        }
      }
      if (r === void 0) r = s;
      if (cache.size < 2e4) cache.set(s, r);
      return r;
    }
    t.lang = String(data.sprache || "xx");
    return t;
  }
  var short = (loc) => String(loc || "").slice(0, 2).toLowerCase();
  function pick(code, locale, custom = {}) {
    let c = (code || "auto").toLowerCase();
    if (c === "auto") c = short(locale) || "de";
    if (c === "de") return createT(null);
    return createT(custom[c] || BUILTIN[c] || null);
  }
  function languages(custom = {}) {
    const out = { de: "Deutsch" };
    for (const [c, d] of Object.entries(BUILTIN)) out[c] = String(d.name || c);
    for (const [c, d] of Object.entries(custom)) if (validLang(d)) out[c] = String(d.name || c).slice(0, 40);
    return out;
  }

  // src/lang/en.json
  var en_default = {
    format: "tropfen-sprache",
    v: 1,
    sprache: "en",
    name: "English",
    texte: {
      "eigene Einstellung (Details)": "own setting (details)",
      "1/2 (Standard)": "1/2 (default)",
      "Schlüsselbund geladen ({0}) – Fingerabdruck {1}.": "Keyring loaded ({0}) – fingerprint {1}.",
      "Tropfen {0} — S1 · S2 · S3 · Dateien · BFSK/OFDM-Funk · Live-Funk mit Direktverbindung · Schlüsselbund": "Tropfen {0} — S1 · S2 · S3 · files · BFSK/OFDM radio · live radio with direct link · keyring",
      "{0}: neues Zufallsgeheimnis (≈{1} Bit) – im Schlüsselbund speichern oder notieren.": "{0}: new random secret (≈{1} bits) – save it in the keyring or write it down.",
      "Hashe {0} …": "Hashing {0} …",
      Vorlauf: "Lead-in",
      "≈ {0} kbit/s netto · braucht ≈ {1} dB SNR je Träger": "≈ {0} kbit/s net · needs ≈ {1} dB SNR per carrier",
      "Band {0} · {1}": "Band {0} · {1}",
      "Eigene Einstellung (unter „Details“) – {0}": "Own setting (under “Details”) – {0}",
      "  ⚠ Schwaches/Standard-Geheimnis bei {0}.": "  ⚠ Weak/default secret for {0}.",
      "Neue Geheimnisse erzeugt (S1/S2 je ≈175 Bit, S3 ≈262 Bit + Zusatzschlüssel ≈262 Bit). Jetzt als EINE Datei speichern.": "New secrets generated (S1/S2 ≈175 bits each, S3 ≈262 bits + additional key ≈262 bits). Now save them as ONE file.",
      "Speichere Schlüsselbund …": "Saving keyring …",
      "Lade Schlüsselbund …": "Loading keyring …",
      "Schlüsselbund „{0}“ gespeichert ({1}) – bleibt auch nach dem Beenden. Die Datei ist NICHT verschlüsselt.": "Keyring “{0}” saved ({1}) – it stays after closing. The file is NOT encrypted.",
      "Schlüsselbund „{0}“ gelöscht.": "Keyring “{0}” deleted.",
      Sprache: "Language",
      "Die Sprache wechselt beim nächsten Start von Tropfen.\nLanguage changes the next time Tropfen starts.": "Language changes the next time Tropfen starts.",
      "Tropfen – bitte einmal lesen": "Tropfen – please read once",
      "• Die Standard-Schlüssel sind öffentlich (nur Tarnung). Für echte Geheimhaltung einen eigenen Schlüsselbund anlegen (bei S1/S2/S3 „Würfeln“, dann „Aktuellen speichern als…“) und nur persönlich oder über den Schlüsseltausch weitergeben.\n\n• Die Verschlüsselung ist gegen Testvektoren geprüft, aber nicht von unabhängiger Seite auditiert. Tropfen kommt ohne Gewähr (MIT-Lizenz).\n\n• Funk: Im Amateurfunk sind verschlüsselte Aussendungen verboten; PMR446, Freenet und CB sind je nach Land eingeschränkt.\n\n• Weitergabe/Nutzung in anderen Ländern: dort geltende Gesetze zu Verschlüsselung beachten.\n\n• Discord-Plugin: Client-Mods verstoßen gegen die Discord-Nutzungsbedingungen.": "• The default keys are public (camouflage only). For real secrecy create your own keyring (“Roll” for S1/S2/S3, then “Save current as…”) and only pass it on in person or via the key exchange.\n\n• The encryption is checked against test vectors but has not been independently audited. Tropfen comes without warranty (MIT license).\n\n• Radio: encrypted transmissions are forbidden in amateur radio; PMR446, Freenet and CB are restricted depending on the country.\n\n• Passing on/using it in other countries: observe the local laws on encryption.\n\n• Discord plugin: client mods violate the Discord Terms of Service.",
      Erweiterungen: "Extensions",
      "Rechne (Argon2id + scrypt / Auto-Suche) …": "Computing (Argon2id + scrypt / auto search) …",
      "Ausgabe kopiert.": "Output copied.",
      "Gespeichert.": "Saved.",
      "Analysiere Audio (OFDM, sonst BFSK) …": "Analysing audio (OFDM, otherwise BFSK) …",
      "Analysiere {0} Aufnahmen (OFDM) …": "Analysing {0} recordings (OFDM) …",
      "Laden fehlgeschlagen": "Loading failed",
      "Entschlüssle empfangene Datei …": "Decrypting received file …",
      "Bericht der Gegenstelle": "Report from the other side",
      "{0}:\n{1}\n\nDiese Einstellung jetzt übernehmen?": "{0}:\n{1}\n\nApply this setting now?",
      "OFDM-WAV fehlerfrei empfangen (LDPC + CRC-32): {0}.{1} Band/Modulation/Coderate für die Antwort übernommen. – Jetzt „Decodieren“.": "OFDM WAV received without errors (LDPC + CRC-32): {0}.{1} Band/modulation/code rate adopted for the reply. – Now “Decode”.",
      "Erzeuge Kanaltest-WAV …": "Generating channel test WAV …",
      "Werte Kanaltest aus …": "Evaluating channel test …",
      "Kanaltest – {0}": "Channel test – {0}",
      "Kanaltest übernommen: {0}, {1} {2}, Pegel {3} → {4} kbit/s netto. Ausgabe-Format auf „Audio WAV“ gestellt. PC-Lautstärke und Funkgerät so lassen wie beim Test!": "Channel test applied: {0}, {1} {2}, level {3} → {4} kbit/s net. Output format set to “Audio WAV”. Keep PC volume and radio exactly as during the test!",
      "Erzeuge Antwort-WAV …": "Generating reply WAV …",
      "  ⚠ Schwaches/Standard-Geheimnis bei {0} – die Datei ist damit NICHT geschützt.": "  ⚠ Weak/default secret for {0} – the file is NOT protected by it.",
      "Verschlüssele {0} ({1}) …": "Encrypting {0} ({1}) …",
      "Datei entschlüsselt und vollständig geprüft (Stufe {0}): gespeichert als {1} ({2}, {3}).": "File decrypted and fully verified (stage {0}): saved as {1} ({2}, {3}).",
      "Entschlüssele {0} …": "Decrypting {0} …",
      "Datei versteckt (Stufe {0}): {1} ({2}) im Bild {3} ({4}). Öffnen mit „Datei entschlüsseln…“ (Bild wählen).": "File hidden (stage {0}): {1} ({2}) in the image {3} ({4}). Open it with “Decrypt file…” (choose the image).",
      "Verstecke {0} im Bild …": "Hiding {0} in the image …",
      "Bereite {0} für den Funk vor …": "Preparing {0} for radio …",
      "Nachschub-WAV": "Top-up WAV",
      "Wie viele weitere Pakete? (Sitzung {0}: {1} nötig, bisher {2} erzeugt; je Paket ≈ {3} s)": "How many more packets? (session {0}: {1} needed, {2} generated so far; ≈ {3} s per packet)",
      "Erzeuge Nachschub …": "Generating top-up …",
      "Fenster „Live-Funk“": "Window “Live radio”",
      "Hilfe & Dokumentation — Tropfen {0}": "Help & documentation — Tropfen {0}",
      "tkinter fehlt – unter Linux z. B.: sudo apt install python3-tk": "tkinter missing – on Linux e.g.: sudo apt install python3-tk",
      "Wie System": "Like system",
      Hell: "Light",
      Dunkel: "Dark",
      Binär: "Binary",
      Text: "Text",
      Auto: "Auto",
      "Schlüsselbund – Master S1/S2/S3 und Zusatzschlüssel in EINER Datei (.json oder .wav)": "Keyring – master S1/S2/S3 and additional key in ONE file (.json or .wav)",
      "Alles neu erzeugen…": "Generate everything new…",
      "Schlüsselbund speichern…": "Save keyring…",
      "Schlüsselbund laden…": "Load keyring…",
      "Gespeicherte Schlüsselbunde (Personen) – bleiben erhalten, auch nach dem Beenden": "Saved keyrings (people) – kept even after closing",
      Einsetzen: "Use",
      "Aktuellen speichern als…": "Save current as…",
      "Löschen…": "Delete…",
      "⟳ Geräte-Sync…": "⟳ Device sync…",
      "▦ Einmal-QR…": "▦ One-time QR…",
      "🧩 Erweiterungen…": "🧩 Extensions…",
      "S1 – Verschleierung (intern getrennt: 1a Lexikon · 1b Permutation · 1c Digraph/Kalender · 1d Feistel 10 Runden/Transposition/Maske)": "S1 – obfuscation (internally separate: 1a lexicon · 1b permutation · 1c digraph/calendar · 1d Feistel 10 rounds/transposition/mask)",
      "Master S1:": "",
      "S2 – XChaCha20-Poly1305, eigener Schlüssel pro Nachricht (Argon2id + scrypt + HKDF)": "S2 – XChaCha20-Poly1305, own key per message (Argon2id + scrypt + HKDF)",
      "Master S2:": "",
      "S3 – Hochsicherheit: SHAKE256 → XChaCha20-Poly1305 → AES-256 (Argon2id 320 MiB + scrypt, HMAC-SHA-512)": "S3 – high security: SHAKE256 → XChaCha20-Poly1305 → AES-256 (Argon2id 320 MiB + scrypt, HMAC-SHA-512)",
      "Master S3:": "",
      "Kalender (wirkt auf S1)": "Calendar (affects S1)",
      "Dateien – jede Größe und Art (Video wie AV1/MKV, Bilder, PDF, Archive …), verschlüsselt mit Stufe 2 bzw. 3 (nach „Bis Stufe“)": "Files – any size and type (video like AV1/MKV, images, PDF, archives …), encrypted with stage 2 or 3 (per “Up to stage”)",
      "Datei verschlüsseln…": "Encrypt file…",
      "Ordner verschlüsseln…": "Encrypt folder…",
      "Datei entschlüsseln…": "Decrypt file…",
      "🖼 Im Bild verstecken…": "🖼 Hide in image…",
      "Datei per Funk (OFDM-WAV)…": "File via radio (OFDM WAV)…",
      "Ergebnis: Datei „name.ext.trpf“ – Name, Größe und Datum sind mitverschlüsselt. Tipp: Dateien/Ordner einfach aufs Fenster ziehen.": "Result: file “name.ext.trpf” – name, size and date are encrypted too. Tip: just drag files/folders onto the window.",
      "📂 Ergebnis zeigen": "📂 Show result",
      "Ausgabe-Format": "Output format",
      "Text/Code": "Text/code",
      "Binär (0/1)": "Binary (0/1)",
      "Audio WAV": "",
      "Ton (WAV und Live-Funk)": "Sound (WAV and live radio)",
      "Qualitätstest (live, automatisch)": "Quality test (live, automatic)",
      "Kanaltest-WAV erzeugen…": "Generate channel test WAV…",
      "Kanaltest auswerten…": "Evaluate channel test…",
      "sr (beide)": "sr (both)",
      "Band (Profil)": "Band (profile)",
      Modulation: "Modulation",
      Coderate: "Code rate",
      Pegel: "Level",
      "Rahmenlänge (s)": "Frame length (s)",
      "WAV max. (s, 0 = frei)": "WAV max. (s, 0 = unlimited)",
      "Zusatzpakete (%)": "Extra packets (%)",
      "Nachschub-WAV…": "Top-up WAV…",
      Encodieren: "Encode",
      Decodieren: "Decode",
      "Aus Zwischenablage entschlüsseln": "Decrypt from clipboard",
      "Kopieren Ausgabe": "Copy output",
      "Speichern…": "Save…",
      "Laden… (Text/WAV)": "Load… (text/WAV)",
      "Bereit.": "Ready.",
      Abbrechen: "Cancel",
      Toplevel: "",
      "Bitte warten": "Please wait",
      "Tropfen rechnet oder speichert gerade. Bitte kurz warten (oder „Abbrechen“) und dann schließen.": "Tropfen is computing or saving. Please wait a moment (or “Cancel”) and then close.",
      "Datei als Zusatzschlüssel wählen (Inhalt wird gehasht)": "Choose a file as additional key (its content is hashed)",
      "Zusatzschlüssel aus „{0}“ übernommen (SHA-512 der Datei).": "Additional key taken from “{0}” (SHA-512 of the file).",
      "OFDM: Vorlauf muss zwischen 0 und 10 Sekunden liegen.": "OFDM: lead-in must be between 0 and 10 seconds.",
      Rahmenlänge: "Frame length",
      "WAV max.": "",
      Zusatzpakete: "Extra packets",
      " · nur mit ≥ 5 kHz NF-Bandbreite (Datenbuchse/Kabel)": " · only with ≥ 5 kHz audio bandwidth (data port/cable)",
      "Stufe ": "Stage ",
      "Kalender ist aktiv: bitte dasselbe Datum eintragen, das beim Encodieren benutzt wurde.": "Calendar is active: please enter the same date that was used for encoding.",
      "Bitte warten – es läuft noch ein Vorgang (oder „Abbrechen“).": "Please wait – an operation is still running (or “Cancel”).",
      "Breche ab … (der laufende Rechenschritt endet gleich)": "Cancelling … (the current computation step ends shortly)",
      "Schlüsselbund speichern": "Save keyring",
      "Schlüsselbund gespeichert: {0} ({1} KiB) – Fingerabdruck {2}. Die Datei ist NICHT verschlüsselt: wer sie hat, kann alles lesen.": "Keyring saved: {0} ({1} KiB) – fingerprint {2}. The file is NOT encrypted: whoever has it can read everything.",
      "Schlüsselbund laden": "Load keyring",
      "{0} gespeichert": "{0} saved",
      "noch keine – „Aktuellen speichern als…“": "none yet – “Save current as…”",
      "Name der Person (oder Gruppe), z. B. „Anna“:": "Name of the person (or group), e.g. “Anna”:",
      "Schlüsselbund löschen": "Delete keyring",
      "„{0}“ endgültig löschen?\nNachrichten, die damit verschlüsselt wurden, sind danach nur noch mit einer Kopie des Schlüsselbunds lesbar.": "Delete “{0}” permanently?\nMessages encrypted with it can then only be read with a copy of the keyring.",
      "Zwischenablage ist leer.": "Clipboard is empty.",
      Schlüsselbund: "Keyring",
      Hinweis: "Note",
      "Keine Ausgabe zum Speichern.": "No output to save.",
      "Text geladen.": "Text loaded.",
      "Datei per Funk empfangen": "Receive file via radio",
      "Eine verschlüsselte Datei ({0}) ist vollständig angekommen.\nJetzt mit den eingestellten Schlüsseln entschlüsseln, prüfen und speichern?\n(Nein = verschlüsselt als .trpf speichern)": "An encrypted file ({0}) has fully arrived.\nDecrypt, verify and save it now with the current keys?\n(No = save it encrypted as .trpf)",
      "Empfangene Datei verschlüsselt gespeichert: {0} – später mit „Datei entschlüsseln…“ öffnen.": "Received file saved encrypted: {0} – open it later with “Decrypt file…”.",
      "Ordner für die empfangene Datei": "Folder for the received file",
      "Datei per Funk empfangen, entschlüsselt und geprüft: gespeichert als {0} ({1}, {2}).": "File received via radio, decrypted and verified: saved as {0} ({1}, {2}).",
      "Bericht der Gegenstelle ({0}): {1}": "Report from the other side ({0}): {1}",
      "Bericht übernommen: {0}": "Report applied: {0}",
      "Diese WAV enthält einen Schlüsselbund (OFDM). Jetzt laden?\nMaster S1, S2, S3 und der Zusatzschlüssel werden dadurch ersetzt.": "This WAV contains a keyring (OFDM). Load it now?\nMaster S1, S2, S3 and the additional key will be replaced.",
      " „Bis Stufe“ auf 2 gestellt – ob Stufe 2 oder 3, erkennt das Decodieren selbst.": " “Up to stage” set to 2 – decoding detects by itself whether it is stage 2 or 3.",
      " „Bis Stufe“ auf 1 gestellt (die WAV enthält einen Stufe-1-Text).": " “Up to stage” set to 1 (the WAV contains a stage-1 text).",
      " Sitzung aus {0} Paketen zusammengesetzt (nötig {1}, Fountain-Code).": " Session assembled from {0} packets ({1} needed, fountain code).",
      "Kanaltest-WAV speichern": "Save channel test WAV",
      "Kanaltest-WAV gespeichert ({0} s): über die Funkstrecke senden – mit genau der PC-Lautstärke und den Funkgerät-Einstellungen, die später benutzt werden – und beim Empfänger als WAV aufnehmen (mind. 12 kHz, besser 48 kHz, 16 Bit). Dann „Kanaltest auswerten…“.": "Channel test WAV saved ({0} s): send it over the radio link – with exactly the PC volume and radio settings you will use later – and record it at the receiver as WAV (at least 12 kHz, better 48 kHz, 16 bit). Then “Evaluate channel test…”.",
      Kanaltest: "Channel test",
      "Aufnahme des Kanaltests wählen": "Choose the recording of the channel test",
      "Empfehlung übernehmen": "Apply recommendation",
      "Antwort-WAV: Ergebnis + Gegentest…": "Reply WAV: result + counter-test…",
      "Antwort-WAV: nur Ergebnis…": "Reply WAV: result only…",
      "SNR (Median)": "SNR (median)",
      "effektive SNR": "effective SNR",
      "schnellste sichere Einstellung": "fastest safe setting",
      Reserve: "Margin",
      "Test gelesen": "Test read",
      "Kanaltest ausgewertet: ": "Channel test evaluated: ",
      "SNR je Träger (Median über die Zeit), je Profil beim besten Pegel": "SNR per carrier (median over time), per profile at the best level",
      "Antwort-WAV speichern": "Save reply WAV",
      "Verschlüsselte Datei speichern als": "Save encrypted file as",
      "Datei verschlüsseln": "Encrypt file",
      "Ordner verschlüsseln": "Encrypt folder",
      "Verschlüssele Ordner {0} ({1}) …": "Encrypting folder {0} ({1}) …",
      "{0} Dateien einzeln verschlüsselt (Stufe {1}) → {2}.": "{0} files encrypted individually (stage {1}) → {2}.",
      "Verschlüssele jede Datei in {0} …": "Encrypting every file in {0} …",
      "Zielordner für die entschlüsselte Datei": "Target folder for the decrypted file",
      "Datei zum Verstecken wählen": "Choose a file to hide",
      "Tarn-Bild wählen (PNG) – Abbrechen = schlichtes Farbbild": "Choose a cover image (PNG) – Cancel = plain colored image",
      "Bild speichern als": "Save image as",
      "Datei für den Funk wählen (bis 4 MiB – je kleiner, desto besser)": "Choose a file for radio (up to 4 MiB – the smaller the better)",
      "Funk-WAV(s) speichern": "Save radio WAV(s)",
      "Datei per Funk vorbereitet: {0} ({1}, {2}, verschlüsselt Stufe {3}) → {4} WAV-Datei(en) ab {5}: {6}. Fehlen beim Empfänger Pakete: „Nachschub-WAV…“.": "File prepared for radio: {0} ({1}, {2}, encrypted stage {3}) → {4} WAV file(s) from {5}: {6}. If the receiver is missing packets: “Top-up WAV…”.",
      "Nachschub gibt es für die zuletzt erzeugte Sitzung (lange Nachricht oder „Datei per Funk“), solange Tropfen läuft. Die Gegenstelle meldet beim Laden, wie viele Pakete fehlen – jedes neue Paket hilft, egal welche verloren gingen.": "Top-up is available for the most recently generated session (long message or “File via radio”) while Tropfen is running. When loading, the other side reports how many packets are missing – every new packet helps, no matter which ones were lost.",
      "Nachschub-WAV speichern": "Save top-up WAV",
      "Tropfen_Nachschub_{0}.wav": "",
      "Nachschub gespeichert: {0} Pakete (Nr. {1}–{2}), {3} s in {4} WAV-Datei(en) ab {5}.": "Top-up saved: {0} packets (no. {1}–{2}), {3} s in {4} WAV file(s) from {5}.",
      "Live-Funk": "Live radio",
      Startfehler: "Start error",
      "Sprache: automatisch": "Language: automatic",
      "Segoe UI Emoji": "",
      "Explorer-Einbindung…": "Explorer integration…",
      Consolas: "",
      "nur S1 – Verschleierung, KEIN kryptographischer Schutz": "S1 only – obfuscation, NO cryptographic protection",
      "S1 + S2 – verschlüsselt mit Master S2": "S1 + S2 – encrypted with master S2",
      "S1 + S2 + S3 – Hochsicherheit, braucht zusätzlich Master S3 und Zusatzschlüssel": "S1 + S2 + S3 – high security, additionally needs master S3 and additional key",
      "Standardwerte – öffentlich bekannt, schützen nicht": "Default values – publicly known, they do not protect",
      ungültig: "invalid",
      "Fingerabdruck: – (Zusatzschlüssel ungültig)": "Fingerprint: – (additional key invalid)",
      "— keiner —": "— none —",
      "Kennung {0}": "ID {0}",
      "Fingerabdruck: ": "Fingerprint: ",
      Zusatzschlüssel: "Additional key",
      "Audio: „{0}“ ist keine gültige Zahl.": "Audio: “{0}” is not a valid number.",
      "OFDM: Band, Modulation, Coderate oder Pegel ungültig.": "OFDM: band, modulation, code rate or level invalid.",
      " · numpy fehlt": " · numpy missing",
      "BFSK: feste Einstellungen unter „Details“ („Tempo“ und „Fehlerschutz“ gelten für OFDM).": "BFSK: fixed settings under “Details” (“Speed” and “Error protection” apply to OFDM).",
      "schmal (≈ 400–2900 Hz: Mikrofon/Lautsprecher, Funkgerät)": "narrow (≈ 400–2900 Hz: microphone/speaker, radio)",
      "sehr schmal (am robustesten)": "very narrow (most robust)",
      "breit (≈ 400–4750 Hz: Kabel, PC, gute Lautsprecher)": "wide (≈ 400–4750 Hz: cable, PC, good speakers)",
      "Abgebrochen – es wurde nichts gespeichert oder verändert.": "Cancelled – nothing was saved or changed.",
      "Alles neu erzeugen": "Generate everything new",
      "Master S1, S2, S3 und der Zusatzschlüssel werden ersetzt.\nNachrichten, die damit verschlüsselt wurden, sind danach nur noch mit dem alten Schlüsselbund lesbar. Fortfahren?": "Master S1, S2, S3 and the additional key will be replaced.\nMessages encrypted with them can then only be read with the old keyring. Continue?",
      "Gespeicherter Schlüsselbund": "Saved keyring",
      "Geteilter Text steht in der Eingabe – „Encodieren“ verschlüsselt ihn.": "Shared text is in the input – “Encode” encrypts it.",
      "Explorer-Einbindung entfernt.": "Explorer integration removed.",
      "Explorer-Einbindung": "Explorer integration",
      "Tropfen {0} ist geladen und geprüft – wird beim Beenden still installiert.": "Tropfen {0} is downloaded and verified – it will be installed silently when you close.",
      "Neue Version: Tropfen {0} – {1}": "New version: Tropfen {0} – {1}",
      "Keine Erweiterungen installiert.": "No extensions installed.",
      "Fehler (Encodieren)": "Error (encode)",
      " (tatsächliche Bitrate {0} bps, da {1} Samples/Bit)": " (actual bit rate {0} bps, since {1} samples/bit)",
      "Fehler (Decodieren)": "Error (decode)",
      "Decodiert, alle Prüfungen OK. [{0}]": "Decoded, all checks OK. [{0}]",
      Speichern: "Save",
      "Bitte entweder WAV-Aufnahmen oder eine Textdatei laden – nicht gemischt.": "Please load either WAV recordings or one text file – not mixed.",
      "Mehrere Aufnahmen auf einmal gibt es nur mit dem OFDM-Funkmodem. {0}": "Several recordings at once only work with the OFDM radio modem. {0}",
      " ⚠ Audio kaum lesbar: Töne {0}/{1} Hz liegen zu nah für {2} bps (Qualität {3}).": " ⚠ Audio barely readable: tones {0}/{1} Hz are too close for {2} bps (quality {3}).",
      " – Weitere Aufnahmen laden oder beim Absender Nachschub anfordern (dort „Nachschub-WAV…“).": " – Load more recordings or ask the sender for a top-up (“Top-up WAV…” there).",
      "OFDM-Rahmen erkannt, aber nicht decodierbar: {0}": "OFDM frame detected but not decodable: {0}",
      "In den Aufnahmen wurde nichts Lesbares gefunden": "Nothing readable was found in the recordings",
      "Empfangene Datei (verschlüsselt) speichern": "Save received file (encrypted)",
      "Datei per Funk": "File via radio",
      "Datei per Funk entschlüsseln": "Decrypt file via radio",
      "Audio ({0})": "",
      "Schlüsselbund-WAV erkannt, nicht geladen.": "Keyring WAV detected, not loaded.",
      "Kanaltest auswerten": "Evaluate channel test",
      "Segoe UI": "",
      "nötig für {0} {1} + Reserve": "needed for {0} {1} + margin",
      "P{0} bei Pegel {1}": "P{0} at level {1}",
      "Kanaltest-Antwort": "Channel test reply",
      " Über Funk zurücksenden; die Gegenstelle lädt sie mit „Laden…“.": " Send it back via radio; the other side loads it with “Load…”.",
      "Datei zum Verschlüsseln wählen": "Choose a file to encrypt",
      "Ziel und Quelle sind dieselbe Datei.": "Target and source are the same file.",
      ") in {0} s.": ") in {0} s.",
      "Ordner zum Verschlüsseln wählen": "Choose a folder to encrypt",
      "Verschlüsselten Ordner speichern als": "Save encrypted folder as",
      "Zielordner für die verschlüsselten Dateien (nicht im Quellordner)": "Target folder for the encrypted files (not inside the source folder)",
      "Tropfen-Datei (.trpf) wählen": "Choose a Tropfen file (.trpf)",
      "Datei entschlüsseln": "Decrypt file",
      "Zum Verstecken höchstens 64 MiB – größere Dateien mit „Datei verschlüsseln…“.": "At most 64 MiB for hiding – use “Encrypt file…” for larger files.",
      "Im Bild verstecken": "Hide in image",
      "Datei zu groß für den Funk ({0}, Grenze {1}) – lieber „Datei verschlüsseln…“ und anders weitergeben.": "File too large for radio ({0}, limit {1}) – better use “Encrypt file…” and pass it on another way.",
      "Bei {0} kbit/s dauert das etwa {1} Minuten Sendezeit. Trotzdem erzeugen?": "At {0} kbit/s this takes about {1} minutes of airtime. Generate anyway?",
      "Tropfen {0}": "",
      "Bereit: {0}   [{1}]": "Ready: {0}   [{1}]",
      "Hilfe / Dokumentation": "Help / documentation",
      Kontrast: "Contrast",
      "Eingabe (Text/Code ODER Binär 0/1; WAV über „Laden…“):": "Input (text/code OR binary 0/1; WAV via “Load…”):",
      "Eingabe-Format:": "Input format:",
      "Kalender & Audio mitspeichern": "Also save calendar & audio",
      "Person:": "Person:",
      "Bis Stufe:": "Up to stage:",
      Aktiv: "Active",
      "Datum (YYYY-MM-DD oder DD.MM.YYYY; leer = heute beim Encodieren; beim Decodieren Pflicht):": "Date (YYYY-MM-DD or DD.MM.YYYY; empty = today when encoding; required when decoding):",
      "Verfahren:": "Method:",
      "OFDM-Funkmodem (schnell, empfohlen)": "OFDM radio modem (fast, recommended)",
      "BFSK (einfach, ~1 kbit/s)": "BFSK (simple, ~1 kbit/s)",
      "Tempo (Ton-Datei):": "Speed (sound file):",
      "Fehlerschutz:": "Error protection:",
      "Details zeigen": "Show details",
      "misst die Strecke über Live-Funk (die Gegenstelle hat Live an) und stellt das Tempo selbst ein": "measures the link via live radio (the other side has live on) and sets the speed by itself",
      "Ohne Live:": "Without live:",
      "(Test als Datei abspielen, beim Empfänger aufnehmen und auswerten – Hilfe, Kapitel 13)": "(play the test as a file, record it at the receiver and evaluate – help, chapter 13)",
      "Automatisch anpassen & Bitfehler korrigieren (WAV-Messung, Varianten, Fehlerkorrektur – alle Stufen)": "Adapt automatically & correct bit errors (WAV measurement, variants, error correction – all stages)",
      "Vorlauf (s)": "Lead-in (s)",
      Spitzenbegrenzung: "Peak limiting",
      "Decoder (Empfang)": "Decoder (receive)",
      "Invertieren (1↔0)": "Invert (1↔0)",
      "Rückwärts (Bits umkehren)": "Reverse (invert bits)",
      "Ausgabe:": "Output:",
      "Binärpuffer (nach Bit-Optionen):": "Binary buffer (after bit options):",
      " Bit": " bits",
      "Breche ab …": "Cancelling …",
      "Schlüsselbund (Text)": "Keyring (text)",
      "Schlüsselbund (Audio)": "Keyring (audio)",
      "Alle Dateien": "All files",
      "„{0}“ gibt es schon – durch den aktuellen Schlüsselbund ersetzen?": "“{0}” already exists – replace it with the current keyring?",
      "Update-Prüfung nicht möglich: {0}": "Update check not possible: {0}",
      "Tropfen {0} ist aktuell.": "Tropfen {0} is up to date.",
      "Nicht geladen:": "Not loaded:",
      "WAV gespeichert": "WAV saved",
      "{0} WAVs gespeichert ({1} … {2}) – nacheinander senden, die Sendetaste dazwischen kurz loslassen": "{0} WAVs saved ({1} … {2}) – send them one after another, briefly release the transmit key in between",
      "Bis Stufe {0} encodiert, Selbsttest OK, WAV gespeichert{1}.": "Encoded up to stage {0}, self-test OK, WAV saved{1}.",
      "Bis Stufe {0} encodiert ({1}), Selbsttest OK.": "Encoded up to stage {0} ({1}), self-test OK.",
      "Rechne (Argon2id + scrypt": "Computing (Argon2id + scrypt",
      ", OFDM-Modem + Selbsttest": ", OFDM modem + self-test",
      "  (Altformat Tropfen 2.x erkannt – neu verschlüsseln empfohlen)": "  (old format Tropfen 2.x detected – re-encrypting recommended)",
      "Text/WAV": "Text/WAV",
      "Bitte nur EINE Textdatei laden (oder mehrere WAV-Aufnahmen).": "Please load only ONE text file (or several WAV recordings).",
      "Datei zu groß (Grenze {0} MiB).": "File too large (limit {0} MiB).",
      " – jetzt „Decodieren“.": " – now “Decode”.",
      "  (Es waren {0} Nachrichten – die erste steht im Eingabefeld; die anderen einzeln laden.)": "  (There were {0} messages – the first is in the input field; load the others one by one.)",
      " (kein OFDM; BFSK-Aufnahmen bitte einzeln laden).": " (no OFDM; please load BFSK recordings one by one).",
      " (weder OFDM noch BFSK).": " (neither OFDM nor BFSK).",
      "Funk-Datei": "Radio file",
      "Sicherheitsabstand:": "Safety margin:",
      "mehr = sicherer bei schwankendem Empfang (Bewegung, Fading), aber langsamer": "more = safer with fluctuating reception (movement, fading), but slower",
      Schließen: "Close",
      "Antwort an die Gegenstelle (sie braucht DIESE Empfehlung – es ist ihre Senderichtung):": "Reply to the other side (it needs THIS recommendation – it is their sending direction):",
      "Antwort-WAV gespeichert ({0} s): {1}": "Reply WAV saved ({0} s): {1}",
      "Tropfen-Datei": "Tropfen file",
      "Datei verschlüsselt (Stufe {0}): {1} – {2}, {3} → {4} ({5}": "File encrypted (stage {0}): {1} – {2}, {3} → {4} ({5}",
      "Ordner verschlüsselt (Stufe {0}): {1} Dateien, {2} → {3}": "Folder encrypted (stage {0}): {1} files, {2} → {3}",
      "In diesem Bild ist keine Tropfen-Datei versteckt.": "No Tropfen file is hidden in this image.",
      "PNG-Bild": "PNG image",
      Würfeln: "Roll",
      "Tropfen-Vorbereitung": "Tropfen preparation",
      " Bit (mit Zusatzschlüssel)": " bits (with additional key)",
      " Bit + Zusatzschlüssel (Stärke nicht schätzbar)": " bits + additional key (strength cannot be estimated)",
      "„{0}“ fehlt.": "“{0}” is missing.",
      "Explorer-Einbindung: ": "Explorer integration: ",
      "Ordner: {0}\nJSON-Dateien dort ablegen (Format: docs/ERWEITERUNGEN.md), dann Tropfen neu starten.": "Folder: {0}\nPut JSON files there (format: docs/ERWEITERUNGEN.md), then restart Tropfen.",
      "Encodiert – WAV nicht gespeichert (abgebrochen).": "Encoded – WAV not saved (cancelled).",
      "WAV speichern": "Save WAV",
      "Bis Stufe {0} encodiert, Selbsttest OK (auch der OFDM-Rückweg), {1}: {2}.": "Encoded up to stage {0}, self-test OK (including the OFDM return path), {1}: {2}.",
      "WAV→Binär geladen (BFSK). ": "WAV→binary loaded (BFSK). ",
      "OFDM-Text ist kein gültiges UTF-8.": "OFDM text is not valid UTF-8.",
      " – dahinter der Gegentest für die Rückrichtung.": " – followed by the counter-test for the reverse direction.",
      ", vorher komprimiert": ", compressed beforehand",
      " – {0} Verknüpfungen o. Ä. übersprungen": " – {0} links or similar skipped",
      "Bild mit Versteck": "Image with hidden file",
      Selbsttest: "Self-test",
      "Zusatzschlüssel:": "Additional key:",
      "Aus Datei…": "From file…",
      Leeren: "Clear",
      "⚠ numpy fehlt – ": "⚠ numpy missing – ",
      "– keine –": "– none –",
      "Rechtlicher Hinweis: Im Amateurfunk sind verschlüsselte Aussendungen verboten; auf PMR446, Freenet und CB sind Datenaussendungen je nach Land eingeschränkt (Hilfe, Kapitel 23).": "Legal note: encrypted transmissions are forbidden in amateur radio; on PMR446, Freenet and CB data transmissions are restricted depending on the country (help, chapter 20).",
      "Auto (misst selbst)": "Auto (measures itself)",
      "startet …": "starting …",
      "Empfang läuft – bereit, nicht verbunden": "Receiving – ready, not connected",
      "Empfang läuft – nicht verbunden": "Receiving – not connected",
      "ruft die Gegenstelle …": "calling the other side …",
      "Verbindungsaufbau …": "Connecting …",
      "{0} Tage": "{0} days",
      "Stufe (\\d+):": "",
      Downloads: "",
      "Tropfen-Empfang": "Tropfen receiver",
      "{0} min": "",
      "{0} Stunden": "{0} hours",
      "Datei „{0}“": "File “{0}”",
      "Schlüsseltausch nicht möglich: pip install cryptography": "Key exchange not possible: pip install cryptography",
      "Schlüsseltausch ohne Post-Quanten-Schutz (ML-KEM fehlt: pip install -U cryptography)": "Key exchange without post-quantum protection (ML-KEM missing: pip install -U cryptography)",
      "Tropfen-Direktschluessel": "",
      Verbinden: "Connect",
      Trennen: "Disconnect",
      Senden: "Send",
      "Datei senden…": "Send file…",
      "Übertragung abbrechen": "Cancel transfer",
      "sende {0} ({1}, {2}) – geschätzt {3} …": "sending {0} ({1}, {2}) – estimated {3} …",
      "Schlüsseltausch über die Direktverbindung am {0} (Gegenstelle {1}, Vergleichscode {2})": "Key exchange via the direct link on {0} (other side {1}, comparison code {2})",
      "✓ Schlüsselbund gemerkt (Fingerabdruck {0}) – nächstes Mal ohne Code": "✓ Keyring remembered (fingerprint {0}) – next time without code",
      "Vergleichscode bestätigt – der getauschte Schlüsselbund ist gespeichert ({0}). Er gilt ab jetzt für „Schlüssel: Automatisch“ und die nächste Verbindung.": "Comparison code confirmed – the exchanged keyring is saved ({0}). From now on it is used for “Key: automatic” and the next connection.",
      "⚠ Vergleichscode stimmt NICHT – möglicherweise hört jemand dazwischen (Angriff in der Mitte). Verbindung getrennt, nichts gespeichert.": "⚠ Comparison code does NOT match – someone may be listening in between (man-in-the-middle attack). Disconnected, nothing saved.",
      "Reserve {0} dB": "Margin {0} dB",
      "{0} von {1}": "{0} of {1}",
      "{0}/{1} Teile": "{0}/{1} parts",
      "empfangen: {0} vollständig": "received: {0} complete",
      "Tempo senden:": "Send speed:",
      "Tempo empfangen:": "Receive speed:",
      "Direktverbindung – Programm zu Programm: Chat und Dateien in beide Richtungen (verschlüsselt)": "Direct link – program to program: chat and files in both directions (encrypted)",
      "Stimmt – Schlüssel merken": "Matches – remember key",
      "Stimmt nicht – trennen": "Does not match – disconnect",
      Qualitätstest: "Quality test",
      "Erst verbinden – der Qualitätstest misst eine bestehende Verbindung neu.": "Connect first – the quality test re-measures an existing connection.",
      "Ordner für empfangene Dateien": "Folder for received files",
      "Verbinde …": "Connecting …",
      Direktverbindung: "Direct link",
      "Erst verbinden („Verbinden“ – die Gegenstelle braucht laufenden Empfang und denselben Schlüsselbund oder den erlaubten Schlüsseltausch).": "Connect first (“Connect” – the other side needs receiving running and the same keyring or an allowed key exchange).",
      Ich: "Me",
      "Erst verbinden.": "Connect first.",
      "Tausch {0} ({1})": "Exchange {0} ({1})",
      "Unter „Gespeicherte Schlüsselbunde“ als „{0}“ abgelegt (umbenennen: einsetzen und unter neuem Namen speichern).": "Stored under “Saved keyrings” as “{0}” (to rename: use it and save it under a new name).",
      "Qualitätstest läuft": "Quality test running",
      Vollduplex: "Full duplex",
      "{0} min {1} s": "",
      ", {0}/s, noch {1}": ", {0}/s, {1} left",
      ", noch {0}": ", {0} left",
      "senden: „{0}“ {1} ({2} %)": "sending: “{0}” {1} ({2} %)",
      "empfangen: {0} {1} ({2} %)": "receiving: {0} {1} ({2} %)",
      ") → gespeichert: {0}": ") → saved: {0}",
      Gegenstelle: "Other side",
      "Empfangene Dateien": "Received files",
      "{0}\n\n(Ordner ließ sich nicht öffnen: {1})": "{0}\n\n(Folder could not be opened: {1})",
      " (Schlüsseltausch erlaubt)": " (key exchange allowed)",
      "Datei über die Direktverbindung senden": "Send a file via the direct link",
      "zu groß ({0}, Grenze {1} GiB)": "too large ({0}, limit {1} GiB)",
      "Datei „{0}“: {1}": "File “{0}”: {1}",
      "Datei senden": "Send file",
      "Schlüssel merken": "Remember key",
      "Vergleichscode: {0}   – bei beiden gleich? Vorlesen und vergleichen!": "Comparison code: {0}   – the same on both sides? Read it out and compare!",
      "Schlüsseltausch fertig ({0}). Vergleichscode {1}: mit der Gegenstelle vergleichen (vorlesen). Erst danach „Stimmt – Schlüssel merken“.": "Key exchange done ({0}). Comparison code {1}: compare it with the other side (read it out). Only then “Matches – remember key”.",
      "Senden: {0}": "Sending: {0}",
      " – von Hand": " – manual",
      "Empfangen: {0}": "Receiving: {0}",
      "Empfangen: von Hand vorgegeben": "Receiving: set manually",
      " Signal {0} dB": " signal {0} dB",
      "getauschte Schlüssel": "exchanged keys",
      Datei: "File",
      Nachricht: "Message",
      "Datei „{0}“ empfangen ({1}": "File “{0}” received ({1}",
      "technische Details im Verlauf": "technical details in the log",
      "Empfangene Dateien:": "Received files:",
      "Ordner wählen…": "Choose folder…",
      Öffnen: "Open",
      "„{0}“ ({1}) braucht beim jetzigen Tempo (≈ {2} kbit/s) etwa {3}. Trotzdem senden?": "“{0}” ({1}) takes about {3} at the current speed (≈ {2} kbit/s). Send anyway?",
      "⚠ Gespeicherte Schlüsselbunde: {0}": "⚠ Saved keyrings: {0}",
      " (Stufe {0}/10)": " (level {0}/10)",
      " – von Hand vorgegeben": " – set manually",
      "⚠ Datei „{0}“ empfangen, aber nicht gespeichert: {1}": "⚠ File “{0}” received but not saved: {1}",
      "(Auto = misst selbst, je Richtung)": "(Auto = measures itself, per direction)",
      "Vollduplex: gleichzeitig senden und hören (getrennte Wege, z. B. Kabel; gilt sofort)": "Full duplex: send and listen at the same time (separate paths, e.g. cable; applies immediately)",
      "Schlüssel beim Verbinden tauschen": "Exchange keys when connecting",
      "\n\nTipp: so große Dateien besser mit „Verschlüsseln“ als .trpf-Datei auf anderem Weg weitergeben.": "\n\nTip: better pass on such large files as a .trpf file via “Encrypt” and another way.",
      Abgelehnt: "Rejected",
      "antwortet nicht": "not responding",
      "nicht bestätigt": "not confirmed",
      Angriff: "Attack",
      "✓ angekommen: {0}": "✓ arrived: {0}",
      "gesendet: {0}": "sent: {0}",
      "Übertragung abgebrochen: {0}": "Transfer cancelled: {0}",
      "Tempo von Hand: ich sende jetzt mit {0}.": "Manual speed: I now send with {0}.",
      "; Signal der Gegenstelle bei mir: {0}": "; signal of the other side here: {0}",
      "Qualitätstest fertig: ich sende jetzt mit {0}": "Quality test done: I now send with {0}",
      " – von Hand festgelegt": " – set manually",
      "Tempo: {0} → {1}": "Speed: {0} → {1}",
      " (Stufe {0} von 10)": " (level {0} of 10)",
      "Rahmen nicht lesbar ({0}) – wird wiederholt, Tempo sinkt.": "Frame not readable ({0}) – will be repeated, speed goes down.",
      "▶ sendet: ": "▶ sending: ",
      "Direktverbindung: ": "Direct link: ",
      "✓ Qualitätstest: die Gegenstelle empfiehlt {0} (Reserve {1} dB) – übernommen für Live-Funk ohne Verbindung und Ton-Dateien.": "✓ Quality test: the other side recommends {0} (margin {1} dB) – applied for live radio without connection and sound files.",
      "„Wartezeit vor dem Senden“ muss zwischen 0,2 und 10 Sekunden liegen.": "“Wait before sending” must be between 0.2 and 10 seconds.",
      "„längste Sendung“ muss 0 (frei) oder mindestens {0} Sekunden sein – der Verbindungsaufbau der Direktverbindung dauert bis zu 11 Sekunden am Stück.": "“Longest transmission” must be 0 (unlimited) or at least {0} seconds – setting up the direct link takes up to 11 seconds in one go.",
      "Vorlauf der Taste": "Key lead time",
      "Nachlauf der Taste": "Key tail time",
      "Live-Funk – direkt über die Soundkarte · mit Direktverbindung": "Live radio – directly via the sound card · with direct link",
      "Start fehlgeschlagen: {0}": "Start failed: {0}",
      "Empfang läuft ({0} Hz, PTT: {1})": "Receiving ({0} Hz, PTT: {1})",
      "Empfang gestartet: {0} Hz, Decoder Schnell (Layered + Genau-Nachlauf), Sendepegel {1} dB. Direktverbindung bereit (Schlüsselbund {2}).": "Receiving started: {0} Hz, fast decoder (layered + exact follow-up), transmit level {1} dB. Direct link ready (keyring {2}).",
      "Empfang läuft – sendet …": "Receiving – sending …",
      "Verschlüssele für Live-Funk …": "Encrypting for live radio …",
      "Verschlüssele Datei für Live-Funk …": "Encrypting file for live radio …",
      "Qualitätstest wird gesendet – die Gegenstelle (Live an) misst ihn und antwortet automatisch; die Empfehlung wird dann übernommen.": "Sending quality test – the other side (live on) measures it and replies automatically; the recommendation is then applied.",
      "Qualitätstest: die Gegenstelle meldet, dass auf dieser Strecke keine Einstellung sicher ist.": "Quality test: the other side reports that no setting is safe on this link.",
      "Senden abgebrochen (bereits laufende Wiedergabe endet mit dem aktuellen Teil).": "Sending cancelled (playback already running ends with the current part).",
      "„{0}“ muss zwischen 0 und 5 Sekunden liegen.": "“{0}” must be between 0 and 5 seconds.",
      "Geräte: Eingang (hören) und Ausgang (senden) – Soundkarte, Funk-Interface oder virtuelles Kabel": "Devices: input (listen) and output (send) – sound card, radio interface or virtual cable",
      Betrieb: "Operation",
      "Empfang starten": "Start receiving",
      Stopp: "Stop",
      "Pegel: –": "Level: –",
      "Nachricht senden (Auto-Rate)": "Send message (auto rate)",
      "Nachricht senden (eingestellt)": "Send message (as set)",
      "Datei senden (Auto-Rate)…": "Send file (auto rate)…",
      "Qualitätstest (automatisch)": "Quality test (automatic)",
      "Senden abbrechen": "Cancel sending",
      "Die Soundkarte wird gerade benutzt ({0}) – dort erst „Stopp“.": "The sound card is in use ({0}) – press “Stop” there first.",
      "Leite die Schlüssel der Direktverbindung aus dem Schlüsselbund ab (≈ 2 s) …": "Deriving the direct-link keys from the keyring (≈ 2 s) …",
      "⚠ Standard-Schlüssel: jeder mit Tropfen kann mitlesen und sich verbinden – außer beide Seiten erlauben den Schlüsseltausch.": "⚠ Default keys: anyone with Tropfen can read along and connect – unless both sides allow the key exchange.",
      "Empfang gestoppt.": "Receiving stopped.",
      "Empfang läuft – Senden: {0}": "Receiving – sending: {0}",
      "Schlüssel getauscht": "Keys exchanged",
      "Den getauschten Schlüsselbund jetzt auch im Hauptfenster einsetzen (Fingerabdruck {0})?\nMaster S1, S2, S3 und der Zusatzschlüssel werden dadurch ersetzt (er liegt außerdem als automatischer Schlüsselbund gespeichert).": "Use the exchanged keyring in the main window now as well (fingerprint {0})?\nMaster S1, S2, S3 and the additional key will be replaced (it is also stored as an automatic keyring).",
      "Getauschter Schlüsselbund eingesetzt – Fingerabdruck {0}.": "Exchanged keyring applied – fingerprint {0}.",
      "Erst „Empfang starten“ – gesendet wird über dieselbe Soundkarte.": "Start receiving first – sending uses the same sound card.",
      "Gerade besteht eine Direktverbindung – Nachrichten und Dateien bitte unten über den Chat bzw. „Datei senden…“ schicken (oder erst „Trennen“).": "A direct link is active – please send messages and files via the chat below or “Send file…” (or “Disconnect” first).",
      "Es läuft schon eine Sendung (oder „Senden abbrechen“).": "A transmission is already running (or “Cancel sending”).",
      "Datei für den Live-Funk": "File for live radio",
      "Datei {0} verschlüsselt ({1}) – sende mit Auto-Rate …": "File {0} encrypted ({1}) – sending with auto rate …",
      "Live-Funk: Geräte wählen, „Empfang starten“. Empfangene Nachrichten landen entschlüsselt in der Ausgabe des Hauptfensters. Direktverbindung (unten): eine Seite „Empfang starten“, die andere „Verbinden“ – Chat und Dateien in beide Richtungen. Verschlüsselte Funkübertragungen sind im Amateurfunk verboten – Hilfe, Kapitel 23.": "Live radio: choose devices, “Start receiving”. Received messages appear decrypted in the output of the main window. Direct link (below): one side “Start receiving”, the other “Connect” – chat and files in both directions. Encrypted radio transmissions are forbidden in amateur radio – help, chapter 20.",
      "Neu eingelesen: {0} Eingänge, {1} Ausgänge.": "Re-read: {0} inputs, {1} outputs.",
      Standard: "Default",
      "⚠ Schlüsselbund geändert – der laufende Empfang benutzt für die Direktverbindung noch den alten (Fingerabdruck {0}). „Stopp“ und „Empfang starten“, damit der neue gilt.": "⚠ Keyring changed – the running receiver still uses the old one for the direct link (fingerprint {0}). “Stop” and “Start receiving” to use the new one.",
      "Live-Kanaltest": "Live channel test",
      "Pegel: {0} dBFS": "Level: {0} dBFS",
      "Live-Funk (Verschlüsseln)": "Live radio (encrypt)",
      "Nachricht verschlüsselt (Stufe {0}, {1} Byte) – sende ": "Message encrypted (stage {0}, {1} bytes) – sending ",
      "Live-Funk (Datei)": "Live radio (file)",
      "Qualitätstest (Kanaltest)": "Quality test (channel test)",
      "Eingang (hören von):": "Input (listen from):",
      "Ausgang (senden an):": "Output (send to):",
      "Abtastrate:": "Sample rate:",
      "Geräte neu einlesen": "Re-read devices",
      "automatisch antworten (Bericht auf Probe, OK bzw. Nachschub auf Sitzungen)": "reply automatically (report on probe, OK or top-up on sessions)",
      "Wartezeit vor dem Senden (s):": "Wait before sending (s):",
      "längste Sendung (s, 0 = frei):": "Longest transmission (s, 0 = unlimited):",
      " (Während der Empfang läuft, werden neue Geräte erst nach „Stopp“ erkannt.)": " (While receiving, new devices are only detected after “Stop”.)",
      "Beim Stoppen: {0}": "On stop: {0}",
      " ⚠ zu laut": " ⚠ too loud",
      "▶ sende: {0}": "▶ send: {0}",
      "Entschlüsseln: {0}": "Decrypt: {0}",
      "mit Auto-Rate (erst Probe) …": "with auto rate (probe first) …",
      "mit der eingestellten Einstellung …": "with the selected setting …",
      "– für Live-Funk ohne Verbindung (Rundruf) und Binär; beide Seiten gleich einstellen": "– for live radio without connection (broadcast) and binary; set both sides the same",
      "Empfang läuft": "Receiving",
      "◀ Bericht: {0}": "◀ report: {0}",
      "◀ Steuerrahmen: {0}": "◀ control frame: {0}",
      "◀ Testrahmen P{0} {1} dB: SNR {2} dB": "◀ test frame P{0} {1} dB: SNR {2} dB",
      " (fehlen {0})": " ({0} missing)",
      "◀ vollständig: {0} ({1}, {2} Pakete, nötig {3})": "◀ complete: {0} ({1}, {2} packets, {3} needed)",
      "◀ Nachricht ({0} Byte, SNR {1} dB)": "◀ message ({0} bytes, SNR {1} dB)",
      "Spiel/Discord: „Als Spiel-Mikrofon“ – Tropfen sendet in ein virtuelles Kabel, das Spiel nimmt es als Mikrofon „CABLE Output“ (dort Rauschunterdrückung aus).": "Game/Discord: “As game microphone” – Tropfen sends into a virtual cable, the game takes it as microphone “CABLE Output” (turn noise suppression off there).",
      "Ein virtuelles Mikrofon über PulseAudio/PipeWire anlegen?\n\nTropfen sendet dann in den Ausgang „{0}“; im Spiel/Discord als Mikrofon „{1}“ wählen. Kein Treiber nötig; gilt bis zum Neustart des Tonsystems.": "Create a virtual microphone via PulseAudio/PipeWire?\n\nTropfen then sends to the output “{0}”; choose “{1}” as microphone in the game/Discord. No driver needed; lasts until the sound system restarts.",
      "Damit Spiele und Discord Tropfen als Mikrofon sehen, braucht Windows einen Audiotreiber – ein virtuelles Kabel. Tropfen installiert dafür VB-CABLE:\n\n1. lädt das Paket direkt vom Hersteller (vb-audio.com, ≈ 1,3 MB),\n2. prüft die digitale Signatur (nur echt von VB-Audio wird gestartet),\n3. startet den Installer – Windows fragt nach Administratorrechten (Ja), im Installer „Install Driver“.\n\nDanach sucht Tropfen das Kabel selbst und stellt „Senden an“ darauf (manchmal erst nach einem Neustart des PCs).\n\n{0}\n\nJetzt installieren?": "For games and Discord to see Tropfen as a microphone, Windows needs an audio driver – a virtual cable. Tropfen installs VB-CABLE for this:\n\n1. downloads the package directly from the vendor (vb-audio.com, ≈ 1.3 MB),\n2. checks the digital signature (only genuine VB-Audio is started),\n3. starts the installer – Windows asks for administrator rights (Yes), in the installer “Install Driver”.\n\nAfterwards Tropfen finds the cable by itself and sets “Send to” to it (sometimes only after restarting the PC).\n\n{0}\n\nInstall now?",
      "✓ Spiel-Mikrofon: Tropfen sendet an „{0}“. Im Spiel/Discord als Mikrofon „{1}“ wählen, Rauschunterdrückung/Echo-Unterdrückung/automatische Lautstärke aus, „immer senden“ statt Sprachaktivierung.": "✓ Game microphone: Tropfen sends to “{0}”. Choose “{1}” as microphone in the game/Discord, turn off noise suppression/echo cancellation/automatic gain, “always transmit” instead of voice activity.",
      "startet … (Schlüssel werden vorbereitet)": "starting … (keys are being prepared)",
      "Live-Funk – direkt mit der Gegenstelle (Text oben eintippen, Dateien)": "Live radio – directly with the other side (type text above, files)",
      "Als Spiel-Mikrofon…": "As game microphone…",
      "▶ Live verbinden": "▶ Live connect",
      "✓ Code stimmt": "✓ Code matches",
      "Senden (Eingabefeld)": "Send (input field)",
      "■ Trennen / aus": "■ Disconnect / off",
      "Mehr…": "More…",
      "aus – „Live verbinden“ auf beiden Seiten (oder eine Seite verbindet, die andere hat Live an)": "off – “Live connect” on both sides (or one side connects while the other has live on)",
      "Tempo: senden „{0}“ / {1}, empfangen „{2}“ / {3}.": "Speed: send “{0}” / {1}, receive “{2}” / {3}.",
      "Als Spiel-Mikrofon": "As game microphone",
      "Android erlaubt Apps nicht, anderen Apps ein Mikrofon anzubieten (nur mit Root). Am Handy geht das leider nicht – am PC schon.": "Android does not allow apps to offer a microphone to other apps (root only). Unfortunately this does not work on the phone – it does on the PC.",
      "macOS: ein virtuelles Kabel wie „BlackHole“ installieren und hier bei „Senden an“ wählen; im Spiel als Mikrofon „BlackHole“.": "macOS: install a virtual cable like “BlackHole” and choose it here under “Send to”; in the game choose “BlackHole” as microphone.",
      "Installer gestartet ({0}). Im Installer „Install Driver“ – Tropfen sucht das Kabel danach selbst (bis 5 Minuten).": "Installer started ({0}). In the installer “Install Driver” – Tropfen then finds the cable by itself (up to 5 minutes).",
      "Kabel noch nicht gefunden – den PC neu starten, dann „Als Spiel-Mikrofon…“ nochmal.": "Cable not found yet – restart the PC, then “As game microphone…” again.",
      "Erst oben ins Eingabefeld schreiben, dann „Senden“.": "Write into the input field above first, then “Send”.",
      "Live-Funk (ohne Verbindung): die Nachricht geht an alle, die zuhören – wer Live an hat, bestätigt.": "Live radio (without connection): the message goes to everyone listening – whoever has live on confirms.",
      "Qualitätstest: erst wenn die Verbindung steht.": "Quality test: only once the connection is up.",
      "Qualitätstest (Live-Funk) gesendet – warte auf die Antwort der Gegenstelle (Live an) …": "Quality test (live radio) sent – waiting for the reply of the other side (live on) …",
      "Gegenstelle: {0}{1}   (alles in der Ausgabe)": "Other side: {0}{1}   (everything in the output)",
      "Live: Nachricht der Gegenstelle empfangen (steht in der Ausgabe).": "Live: message from the other side received (it is in the output).",
      "Vergleichscode {0} – bei beiden gleich? Dann „Code stimmt“ (nur beim ersten Mal).": "Comparison code {0} – the same on both sides? Then “Code matches” (only the first time).",
      "cable input": "",
      "cable output": "",
      "⚠ Spiel-Mikrofon: {0}": "⚠ Game microphone: {0}",
      "✓ {0} Im Spiel/Discord als Mikrofon „{1}“ wählen.": "✓ {0} Choose “{1}” as microphone in the game/Discord.",
      "Live: gesendet „{0}{1}“ – Bestätigung folgt.": "Live: sent “{0}{1}” – confirmation follows.",
      "Qualitätstest läuft – beide Seiten senden Proben und messen neu …": "Quality test running – both sides send probes and re-measure …",
      "Live: Qualitätstest angefordert – beide Seiten senden Proben und passen das Tempo an.": "Live: quality test requested – both sides send probes and adjust the speed.",
      "Gegenstelle: {0}": "Other side: {0}",
      "Live-Funk: Nachricht empfangen – entschlüsselt in der Ausgabe (sonst „Decodieren“).": "Live radio: message received – decrypted in the output (otherwise “Decode”).",
      "Hören von:": "Listen from:",
      "Senden an:": "Send to:",
      "🧭 Einrichtungshilfe…": "🧭 Setup help…",
      "{0} Eingänge, {1} Ausgänge gefunden": "{0} inputs, {1} outputs found",
      "{0}\n\nStattdessen die Herstellerseite öffnen und VB-CABLE von Hand installieren (entpacken, Setup als Administrator starten, „Install Driver“)?": "{0}\n\nOpen the vendor page instead and install VB-CABLE manually (unzip, run setup as administrator, “Install Driver”)?",
      " (während Live läuft nicht neu – erst „Trennen / aus“)": " (not while live is running – “Disconnect / off” first)",
      "Band P{0}: {1} dB": "Band P{0}: {1} dB",
      " · die Gegenstelle stellt ihr Tempo nach meiner Messung ein.": " · the other side sets its speed according to my measurement.",
      "Datei empfangen: {0}": "File received: {0}",
      "Live: Datei empfangen – {0}": "Live: file received – {0}",
      "Live an: „Senden“ funkt an alle, die zuhören (ohne feste Verbindung) – „Live verbinden“ für eine feste Verbindung mit Bestätigung.": "Live on: “Send” broadcasts to everyone listening (without a fixed connection) – “Live connect” for a fixed connection with confirmation.",
      "✓ verbunden – oben schreiben und „Senden“; Empfangenes erscheint in der Ausgabe.": "✓ connected – write above and “Send”; received items appear in the output.",
      "Nicht verbunden. ": "Not connected. ",
      "✓ Qualitätstest fertig: ich sende jetzt mit {0}": "✓ Quality test done: I now send with {0}",
      " · Signal der Gegenstelle hier: {0}": " · signal of the other side here: {0}",
      " (von Hand festgelegt)": " (set manually)",
      "Ordner (OneDrive, Dropbox, Google Drive, USB …)": "Folder (OneDrive, Dropbox, Google Drive, USB …)",
      "Privater GitHub-Gist": "Private GitHub gist",
      "Privates GitHub-Repository": "Private GitHub repository",
      "Eigener Sync-Server": "Own sync server",
      "✓ Abgeglichen: {0} neu, {1} geändert, {2} gelöscht – {3} Schlüsselbunde auf allen Geräten.": "✓ Synced: {0} new, {1} changed, {2} deleted – {3} keyrings on all devices.",
      "Geräte-Sync – Schlüsselbunde auf allen Geräten gleich": "Device sync – the same keyrings on all devices",
      "Ordner:": "Folder:",
      "Gist-ID:": "Gist ID:",
      "Repository:": "",
      "Server-Adresse:": "Server address:",
      "Token:": "",
      "Letzter Abgleich: {0}": "Last sync: {0}",
      "Noch nie abgeglichen.": "Never synced yet.",
      "Gleiche ab … (Schlüssel aus dem Passwort ableiten, Ablage lesen und schreiben)": "Syncing … (deriving the key from the password, reading and writing the storage)",
      "Geräte-Sync …": "Device sync …",
      "Exportiere Tresor …": "Exporting vault …",
      "Importiere Tresor …": "Importing vault …",
      "GitHub-Token:": "GitHub token:",
      "Sync-Ordner wählen": "Choose sync folder",
      "Sync: {0}": "",
      "⚠ Bitte das Sync-Passwort eingeben.": "⚠ Please enter the sync password.",
      "Tresor exportieren": "Export vault",
      "⚠ Bitte das Sync-Passwort des anderen Geräts eingeben.": "⚠ Please enter the sync password of the other device.",
      "Tresor importieren": "Import vault",
      "Geräte-Sync: {0} neu, {1} geändert, {2} gelöscht.": "Device sync: {0} new, {1} changed, {2} deleted.",
      "Einen Ordner wählen, den dein Cloud-Programm auf allen Geräten abgleicht (z. B. OneDrive\\Tropfen). Tropfen legt dort „tropfen-sync.trps“ an und liest auch Konfliktkopien des Cloud-Dienstes.": "Choose a folder that your cloud program syncs on all devices (e.g. OneDrive\\Tropfen). Tropfen creates “tropfen-sync.trps” there and also reads conflict copies of the cloud service.",
      "Gist-ID leer lassen: beim ersten Abgleich wird ein privater Gist angelegt – die ID dann auf den anderen Geräten eintragen.": "Leave the gist ID empty: a private gist is created on the first sync – then enter the ID on the other devices.",
      "Als „besitzer/name“, z. B. chaosmax4-hash/tropfen-sync (privates Repository).": "As “owner/name”, e.g. chaosmax4-hash/tropfen-sync (private repository).",
      "z. B. http://192.168.1.10:8765/derk – Server starten mit: python tools/sync_server.py --token GEHEIM": "e.g. http://192.168.1.10:8765/derk – start the server with: python tools/sync_server.py --token SECRET",
      "Geräte-Sync nicht möglich: {0}": "Device sync not possible: {0}",
      "Alle deine Geräte (PC, Handy, Discord-Plugin) teilen einen verschlüsselten Tresor mit deinen gespeicherten Schlüsselbunden. Wo er liegt, wählst du hier – dort sieht man nur verschlüsselte Daten. Auf jedem Gerät dasselbe Sync-Passwort eingeben. Änderungen und Löschungen wandern mit.": "All your devices (PC, phone, Discord plugin) share an encrypted vault with your saved keyrings. You choose here where it is stored – only encrypted data can be seen there. Enter the same sync password on every device. Changes and deletions are carried over.",
      "Ablageort:": "Location:",
      "Sync-Passwort:": "Sync password:",
      "auf diesem Gerät merken": "remember on this device",
      "Beim Start und nach jeder Änderung automatisch abgleichen": "Sync automatically at start and after every change",
      "⟳ Jetzt abgleichen": "⟳ Sync now",
      "Tresor exportieren…": "Export vault…",
      "Tresor importieren…": "Import vault…",
      "Hinweis: Wie die Schlüsselbunde selbst ist ein gemerktes Sync-Passwort auf diesem Gerät NICHT verschlüsselt. GitHub-Token: github.com → Settings → Developer settings → Personal access tokens (Gist: Recht „gist“; Repository: fein-granular, nur dieses Repo, „Contents: read & write“). Eigener Server: tools/sync_server.py.": "Note: like the keyrings themselves, a remembered sync password is NOT encrypted on this device. GitHub token: github.com → Settings → Developer settings → Personal access tokens (gist: scope “gist”; repository: fine-grained, only this repo, “Contents: read & write”). Own server: tools/sync_server.py.",
      "Tropfen-Sync": "Tropfen sync",
      "✓ Gespeichert: {0}": "✓ Saved: {0}",
      Alle: "All",
      "Wählen…": "Choose…",
      "5 Minuten": "5 minutes",
      "15 Minuten": "15 minutes",
      "1 Stunde": "1 hour",
      "Einmal-QR": "One-time QR",
      "Schlüsselbund übernommen. Unter welchem Namen speichern?": "Keyring applied. Save it under which name?",
      "Einmal-QR – Schlüsselbund übertragen": "One-time QR – transfer keyring",
      "Dieser QR ist mit einem Code geschützt.\nCode (8 Zeichen, steht beim Absender unter dem QR):": "This QR is protected with a code.\nCode (8 characters, shown below the QR at the sender):",
      "Abgelaufen – bei Bedarf einen neuen QR zeigen.": "Expired – show a new QR if needed.",
      "Zeigt den aktuellen Schlüsselbund (Master S1/S2/S3 + Zusatzschlüssel) als QR-Code. Das andere Gerät scannt ihn mit der Kamera (öffnet Tropfen Web) oder fügt den Link in Tropfen ein. Jedes Gerät nimmt ihn nur einmal an; nach Ablauf ist er ungültig.": "Shows the current keyring (master S1/S2/S3 + additional key) as a QR code. The other device scans it with the camera (opens Tropfen Web) or pastes the link into Tropfen. Each device accepts it only once; after it expires it is invalid.",
      "Gültig:": "Valid:",
      "zusätzlich mit Code schützen (Code mündlich sagen)": "additionally protect with a code (say the code aloud)",
      "QR zeigen": "Show QR",
      "Empfangen: Link aus der Handy-Kamera hier einfügen": "Receive: paste the link from the phone camera here",
      Übernehmen: "Apply",
      "Code: ": "Code: ",
      "noch {0}:{1}": "{0}:{1} left",
      Ruf: "Call",
      Annahme: "Accept",
      Bestätigung: "Confirmation",
      Daten: "Data",
      Quittung: "Acknowledgement",
      "Verbunden ✓ – gleicher Schlüsselbund ({0})": "Connected ✓ – same keyring ({0})",
      "kein Rahmen der Direktverbindung": "not a direct-link frame",
      "Inhalt unlesbar": "Content unreadable",
      "zu kurz": "too short",
      "keine gültige Zahl": "not a valid number",
      "Datenrahmen zu kurz": "Data frame too short",
      "Datenrahmen: ungültige Kopfdaten": "Data frame: invalid header",
      "Datenrahmen: Länge passt nicht": "Data frame: length does not match",
      "{0} {1} · P{2} · {3} kbit/s": "{0} {1} · P{2} · {3} kbit/s",
      "Qualitätstest angefordert – meine Proben gehen mit der nächsten Sendung hinaus, die Gegenstelle antwortet mit ihren.": "Quality test requested – my probes go out with the next transmission, the other side answers with theirs.",
      "Verbindungsruf + Probe": "Connection call + probe",
      "Rufe die Gegenstelle (Versuch {0}) …": "Calling the other side (attempt {0}) …",
      "Verbindung getrennt.": "Disconnected.",
      " {0} ausgehende Übertragung(en) nicht zugestellt.": " {0} outgoing transfer(s) not delivered.",
      " {0} eingehende Übertragung(en) unvollständig – Fertiges bleibt aufgehoben, es geht beim nächsten Senden weiter.": " {0} incoming transfer(s) incomplete – what arrived is kept, it continues with the next send.",
      " Nach dem Wiederverbinden sendet Tropfen sie automatisch weiter.": " After reconnecting Tropfen continues sending them automatically.",
      "Verbunden ✓ – Schlüssel getauscht ({0}). Vergleichscode folgt – vorlesen und vergleichen!": "Connected ✓ – keys exchanged ({0}). Comparison code follows – read it out and compare!",
      " – ⚠ Standard-Schlüssel: jeder mit Tropfen kann sich verbinden": " – ⚠ default keys: anyone with Tropfen can connect",
      ". Ich sende mit {0}.": ". I send with {0}.",
      " Hier ist „Schlüssel beim Verbinden tauschen“ aus.": " “Exchange keys when connecting” is off here.",
      "Abgelehnt: die Gegenstelle hat einen ANDEREN Schlüsselbund (ihre Kennung {0}, meine {1}).{2} Entweder beide denselben Schlüsselbund laden (Fingerabdruck vergleichen – meiner: {3}) oder auf beiden Seiten den Schlüsseltausch erlauben.": "Rejected: the other side has a DIFFERENT keyring (their ID {0}, mine {1}).{2} Either load the same keyring on both sides (compare fingerprints – mine: {3}) or allow the key exchange on both sides.",
      "Verbindung annehmen + Probe": "Accept connection + probe",
      "Angenommen – warte auf die Bestätigung …": "Accepted – waiting for the confirmation …",
      "zu groß": "too large",
      "Datenrahmen: Segmentnummern ungültig": "Data frame: segment numbers invalid",
      "Datenstrom: Metadaten ungültig": "Data stream: metadata invalid",
      "Datenstrom: zu kurz": "Data stream: too short",
      "Datenstrom: Länge ungültig": "Data stream: length invalid",
      "Datenstrom: zu groß": "Data stream: too large",
      "Tropfen/fid|{0}|{1}|": "",
      "Datei „{0}“ wurde während des Sendens verändert – Übertragung abgebrochen.": "File “{0}” was modified while sending – transfer cancelled.",
      "Datei „{0}“ ließ sich nicht vollständig lesen.": "File “{0}” could not be read completely.",
      "Metadaten unvollständig": "Metadata incomplete",
      "Metadaten passen nicht zum Datenstrom": "Metadata does not match the data stream",
      "Größe passt nicht": "Size does not match",
      "entpackt zu groß": "unpacked too large",
      "Nachricht zu groß": "Message too large",
      "send_file: entweder data oder path angeben.": "",
      "Nicht verbunden – erst „Verbinden“.": "Not connected – “Connect” first.",
      "Nachricht zu groß (Grenze {0} MiB) – als Datei senden.": "Message too large (limit {0} MiB) – send it as a file.",
      "Zu groß für die Direktverbindung (Grenze {0} GiB).": "Too large for the direct link (limit {0} GiB).",
      "Dateiname zu lang.": "File name too long.",
      ", messe die Strecke …": ", measuring the link …",
      "messe die Rückrichtung …": "measuring the return direction …",
      "Die Gegenstelle hat einen Qualitätstest angefordert – meine Proben gehen mit der Quittung zurück.": "The other side requested a quality test – my probes go back with the acknowledgement.",
      "Qualitätstest-Proben": "Quality test probes",
      "Tropfen-Empfang-{0}-{1}.part": "",
      "Block ließ sich nicht entschlüsseln (beschädigt oder manipuliert)": "Block could not be decrypted (damaged or manipulated)",
      "Schreiben fehlgeschlagen ({0})": "Writing failed ({0})",
      "Metadaten unlesbar": "Metadata unreadable",
      "Verbindung trennen": "Disconnect",
      "Verbindung trennen (Wiederholung)": "Disconnect (repeat)",
      " Dort ist „Schlüssel beim Verbinden tauschen“ aus.": " “Exchange keys when connecting” is off there.",
      "Verbindungsruf erkannt – ": "Connection call detected – ",
      "Gegenstelle hat angenommen ✓ – ": "The other side accepted ✓ – ",
      "Schlüsseltausch: die Bestätigung ist unvollständig.": "Key exchange: the confirmation is incomplete.",
      "nicht gespeichert ({0})": "not saved ({0})",
      "vom Absender abgebrochen": "cancelled by the sender",
      "⚠ Schlüsseltausch: die Festlegung der Gegenstelle passt nicht – möglicher Angriff in der Mitte. Verbindung getrennt.": "⚠ Key exchange: the other side's commitment does not match – possible man-in-the-middle attack. Disconnected.",
      "Keine Quittung – {0} ({1}) mit Qualitätstest, Versuch {2} von 5.": "No acknowledgement – {0} ({1}) with quality test, attempt {2} of 5.",
      "Die Gegenstelle bestätigt die Verbindung nicht (keine Antwort mehr).": "The other side does not confirm the connection (no more answers).",
      "{0} Segmente mit {1}": "{0} segments with {1}",
      "zu wenig Speicherplatz im Empfangsordner ({0} MiB frei, nötig {1} MiB)": "not enough space in the receive folder ({0} MiB free, {1} MiB needed)",
      "Empfangsordner nicht beschreibbar ({0})": "receive folder not writable ({0})",
      "Vollduplex aus – ab jetzt wieder abwechselnd.": "Full duplex off – taking turns again from now on.",
      "Setze „{0}“ fort …": "Continuing “{0}” …",
      "Direktverbindung: Rahmen mit falscher Prüfsumme ignoriert.": "Direct link: frame with wrong checksum ignored.",
      "Verbindung abgelehnt (anderer Schlüsselbund)": "Connection rejected (different keyring)",
      "Verbindungsversuch mit einem ANDEREN Schlüsselbund abgelehnt (Kennung der Gegenstelle {0}, meine {1}; mein Fingerabdruck {2}).": "Connection attempt with a DIFFERENT keyring rejected (other side's ID {0}, mine {1}; my fingerprint {2}).",
      "Schlüsselbund passt ✓": "Keyring matches ✓",
      "anderer Schlüsselbund: Schlüsseltausch": "different keyring: key exchange",
      "Schlüsseltausch, ": "key exchange, ",
      "Empfang von „{0}“ abgebrochen: {1}.": "Receiving “{0}” cancelled: {1}.",
      Läufe: "Runs",
      "Vollduplex an – beide senden und hören gleichzeitig.": "Full duplex on – both send and listen at the same time.",
      "Vollduplex: bei der Gegenstelle ist es aus – es wird weiter abwechselnd gesendet.": "Full duplex: it is off at the other side – sending continues in turns.",
      "Die Gegenstelle antwortet nicht (dort Live-Funk/Direktverbindung mit Empfang an? Lautstärke, Kabel, Funkgerät?).": "The other side does not answer (live radio/direct link with receiving on there? Volume, cable, radio?).",
      "Die Gegenstelle hat die Verbindung nicht bestätigt.": "The other side did not confirm the connection.",
      "Verbindung verloren (keine Quittung mehr).": "Connection lost (no more acknowledgements).",
      " + Probe": " + probe",
      " ohne Empfangsordner": " without receive folder",
      " für eine Nachricht": " for a message",
      "Rahmen einer Direktverbindung von Tropfen 3.5 empfangen – beide Seiten brauchen Tropfen 3.6.": "Received a direct-link frame from Tropfen 3.5 – both sides need Tropfen 3.6 or newer.",
      "Direktverbindung: {0}": "Direct link: {0}",
      "Die Gegenstelle hat die Verbindung getrennt.": "The other side disconnected.",
      "Die Gegenstelle hat „{0}“ nicht angenommen: {1}.": "The other side did not accept “{0}”: {1}.",
      "nichts schalten (PC, Spiel, Kabel, VOX)": "switch nothing (PC, game, cable, VOX)",
      "seriell RTS (z. B. Digirig)": "serial RTS (e.g. Digirig)",
      "seriell DTR": "serial DTR",
      "CAT über Hamlib rigctld (host:port)": "CAT via Hamlib rigctld (host:port)",
      "Auto-Rate: Ruf + Probe": "Auto rate: call + probe",
      "Auto-Rate: Probe gesendet, warte auf den Bericht der Gegenstelle …": "Auto rate: probe sent, waiting for the other side's report …",
      "Sende {0} ({1} Byte, {2} Pakete) mit P{3}, {4} Bit/Symbol, Rate-Index {5} ({6}).": "Sending {0} ({1} bytes, {2} packets) with P{3}, {4} bits/symbol, rate index {5} ({6}).",
      "Nachschub: sende {0} weitere Pakete (Runde {1} von {2}).": "Top-up: sending {0} more packets (round {1} of {2}).",
      "Nachschub, Runde {0}": "Top-up, round {0}",
      "Rahmen zu lang für den Live-Empfang ({0} s) – die Sendung als WAV aufnehmen und mit „Laden…“ auswerten.": "Frame too long for live receiving ({0} s) – record the transmission as WAV and evaluate it with “Load…”.",
      "Ruf empfangen – messe die Probe ({0} Testrahmen).": "Call received – measuring the probe ({0} test frames).",
      "Antwort: Bericht zur Probe": "Reply: report on the probe",
      "Live-Senden: ohne Probe wird eine Einstellung gebraucht.": "Live sending: without a probe a setting is needed.",
      "eingestellte Einstellung": "selected setting",
      "Live-Senden abgebrochen.": "Live sending cancelled.",
      "Gesendet (ohne Bestätigung).": "Sent (without confirmation).",
      "Zu viele Runden ohne Bestätigung – abgebrochen.": "Too many rounds without confirmation – cancelled.",
      "Auto-Rate: keine Antwort – die Probe wird wiederholt.": "Auto rate: no answer – repeating the probe.",
      "PTT: unbekannte Betriebsart": "PTT: unknown mode",
      "PTT: bitte die serielle Schnittstelle wählen (z. B. COM3 oder /dev/ttyUSB0).": "PTT: please choose the serial port (e.g. COM3 or /dev/ttyUSB0).",
      "Tropfen-Live": "Tropfen live",
      "Tropfen-Live-Senden": "Tropfen live sending",
      "Bericht gesendet: ": "Report sent: ",
      "{0} ({1} Pakete)": "{0} ({1} packets)",
      "Auto-Rate: die Gegenstelle meldet, dass keine Einstellung sicher ist – versuche die robusteste (P0, QPSK 1/2).": "Auto rate: the other side reports that no setting is safe – trying the most robust one (P0, QPSK 1/2).",
      "Auto-Rate: Bericht erhalten – {0} kbit/s mit {1} dB Reserve möglich.": "Auto rate: report received – {0} kbit/s possible with {1} dB margin.",
      "{0} Empfänger haben bestätigt ({1}).": "{0} receivers confirmed ({1}).",
      "Keine Bestätigung erhalten.": "No confirmation received.",
      "PTT: Schnittstelle {0} lässt sich nicht öffnen ({1}).": "PTT: port {0} cannot be opened ({1}).",
      "PTT: rigctld meldet einen Fehler ({0}).": "PTT: rigctld reports an error ({0}).",
      "P{0}, {1} Bit/Symbol, Rate-Index {2} ({3} kbit/s)": "P{0}, {1} bits/symbol, rate index {2} ({3} kbit/s)",
      "keine Einstellung sicher": "no setting safe",
      "Antwort: OK (vollständig)": "Reply: OK (complete)",
      "Nachschub angefordert: es fehlen {0} Pakete.": "Top-up requested: {0} packets missing.",
      "Antwort: Nachschub anfordern": "Reply: request top-up",
      ", Teil {0} von {1}": ", part {0} of {1}",
      "Auto-Rate: kein Bericht – sende mit der eingestellten Einstellung.": "Auto rate: no report – sending with the selected setting.",
      "eingestellte Einstellung, kein Bericht": "selected setting, no report",
      "Auto-Rate: keine Antwort der Gegenstelle – abgebrochen.": "Auto rate: no answer from the other side – cancelled.",
      "PTT: rigctld unter {0} nicht erreichbar ({1}). Läuft rigctld?": "PTT: rigctld not reachable at {0} ({1}). Is rigctld running?",
      "PTT: rigctld hat die Verbindung beendet.": "PTT: rigctld closed the connection.",
      "Tropfen-Live-Vorbereitung": "Tropfen live preparation",
      "Sendung „{0}“ wäre {1} s lang (Grenze {2} s) – nicht gesendet. „WAV max.“ kleiner einstellen.": "Transmission “{0}” would be {1} s long (limit {2} s) – not sent. Set “WAV max.” smaller.",
      "robusteste Einstellung": "most robust setting",
      "Empfehlung der Gegenstelle, {0} kbit/s, Reserve {1} dB": "Recommendation of the other side, {0} kbit/s, margin {1} dB",
      "Gegenstelle bestätigt: vollständig empfangen ({0} Pakete gesendet, nötig {1}).": "Other side confirms: completely received ({0} packets sent, {1} needed).",
      "Senden: {0}: {1}": "Sending: {0}: {1}",
      "Kanal belegt – warte mit dem Senden.": "Channel busy – waiting to send.",
      "1. „Senden an“: wohin Tropfen sendet – für Discord/Spiele das virtuelle Kabel „CABLE Input“, für Funk die Soundkarte am Funkgerät.\n2. „Prüfen über“: wo das Gesendete wieder ankommt – beim Kabel „CABLE Output“, bei einer Soundkarte deren Eingang (Kabel Line-Out → Line-In) oder ein zweites Gerät.\n3. „Schleifentest“: Tropfen spielt 2 Sekunden Prüftöne und hört mit.": "1. “Send to”: where Tropfen sends – for Discord/games the virtual cable “CABLE Input”, for radio the sound card at the radio.\n2. “Check via”: where the sent audio arrives again – for the cable “CABLE Output”, for a sound card its input (cable line-out → line-in) or a second device.\n3. “Loop test”: Tropfen plays 2 seconds of test tones and listens.",
      "Einrichtungshilfe Live-Link": "Live Link setup help",
      "▶ Schleifentest": "▶ Loop test",
      "Prüftöne laufen …": "Test tones playing …",
      Live: "",
      "Bitte beide Geräte wählen.": "Please choose both devices.",
      "Einrichtung übernommen: Senden an „{0}“.": "Setup applied: send to “{0}”.",
      "Prüfen über:": "Check via:",
      "Keine Geräte gefunden – „Geräte neu einlesen“ oder sounddevice installieren.": "No devices found – “Re-read devices” or install sounddevice.",
      "Schleifentest nicht möglich: {0}": "Loop test not possible: {0}",
      Gut: "Good",
      Mittel: "Medium",
      Schlecht: "Poor",
      "{0} Schleifentest: {1} – Pegel {2} dBFS, Störabstand {3} dB, Verzögerung {4} ms.": "{0} Loop test: {1} – level {2} dBFS, signal-to-noise {3} dB, delay {4} ms.",
      "Aufnahme zu kurz.": "Recording too short.",
      "Nichts empfangen: „Hören von“ ist nicht das Gegenstück zu „Senden an“ (bei VB-CABLE: Senden an „CABLE Input“, Hören von „CABLE Output“) oder das Kabel ist nicht installiert.": "Nothing received: “Listen from” is not the counterpart of “Send to” (with VB-CABLE: send to “CABLE Input”, listen from “CABLE Output”) or the cable is not installed.",
      "Windows: Einstellungen → Datenschutz → Mikrofon: Zugriff für Apps erlauben.": "Windows: Settings → Privacy → Microphone: allow apps to access the microphone.",
      "Aufnahme endet zu früh (Verzögerung zu groß?).": "Recording ends too early (delay too large?).",
      "Übersteuert: Pegel am Ausgang oder Eingang verringern.": "Overdriven: lower the level at the output or input.",
      "Sehr leise: Lautstärke von „Senden an“ und Aufnahmepegel von „Hören von“ (Windows-Sound) erhöhen.": "Very quiet: raise the volume of “Send to” and the recording level of “Listen from” (Windows Sound).",
      "Töne sehr ungleich laut: Klangverbesserungen/Equalizer am Gerät ausschalten (Windows-Sound → Eigenschaften → Erweitert).": "Tones very uneven: turn off enhancements/equalizer on the device (Windows Sound → Properties → Advanced).",
      "Viel Störung: Rauschunterdrückung/Echo-Unterdrückung aus, keine anderen Programme auf diesem Kabel.": "Lots of interference: noise suppression/echo cancellation off, no other programs on this cable.",
      "✗ Schleifentest: nichts empfangen.": "✗ Loop test: nothing received.",
      "Das OFDM-Funkmodem braucht numpy:  python -m pip install numpy": "The OFDM radio modem needs numpy:  python -m pip install numpy",
      "Live-Audio braucht sounddevice:  python -m pip install sounddevice": "Live audio needs sounddevice:  python -m pip install sounddevice",
      "PTT über die serielle Schnittstelle braucht pyserial:  python -m pip install pyserial": "PTT via the serial port needs pyserial:  python -m pip install pyserial",
      "VB-CABLE ist Donationware von VB-Audio (vb-audio.com) – Beteiligungen sind willkommen.": "VB-CABLE is donationware by VB-Audio (vb-audio.com) – contributions are welcome.",
      Tropfen: "",
      "Tropfen-Mikrofon": "Tropfen microphone",
      "vincent burel": "",
      "Virtueller Ausgang „{0}“ und Mikrofon „{1}“ angelegt.": "Virtual output “{0}” and microphone “{1}” created.",
      "VB-CABLE ließ sich nicht laden ({0}). Bitte die Herstellerseite öffnen: {1}": "VB-CABLE could not be downloaded ({0}). Please open the vendor page: {1}",
      "Signatur: {0}, {1}": "Signature: {0}, {1}",
      "Lade VB-CABLE vom Hersteller …": "Downloading VB-CABLE from the vendor …",
      "Entpacke und prüfe die Signatur …": "Unpacking and checking the signature …",
      "Starte den Installer (Windows fragt nach Administratorrechten; dort „Install Driver“) …": "Starting the installer (Windows asks for administrator rights; “Install Driver” there) …",
      "Im Paket ist kein Installer (…Setup….exe).": "The package contains no installer (…Setup….exe).",
      "Der Installer hat keine gültige Signatur von VB-Audio – nicht gestartet. {0}": "The installer has no valid VB-Audio signature – not started. {0}",
      "Der Installer wurde nicht gestartet (Administrator-Rückfrage abgelehnt?).": "The installer was not started (administrator prompt declined?).",
      "Tropfen-Spielmikrofon": "Tropfen game microphone",
      "Signatur nicht prüfbar ({0})": "Signature cannot be checked ({0})",
      "pactl: {0} (PulseAudio/PipeWire nötig)": "pactl: {0} (PulseAudio/PipeWire required)",
      "Datei zu groß": "File too large",
      "unsicherer Pfad im Paket": "unsafe path in the package",
      "User-Agent": "",
      "Zip beschädigt": "Zip damaged",
      "Auf diesem System kann Tropfen kein virtuelles Mikrofon anlegen.": "Tropfen cannot create a virtual microphone on this system.",
      "Tropfen.Datei": "",
      "Software\\Classes": "",
      "Tropfen.pyw": "",
      "Tropfen-Datei (verschlüsselt)": "Tropfen file (encrypted)",
      '{0} --oeffnen "%1"': "",
      Microsoft: "",
      Windows: "",
      "Tropfen.cmd": "",
      "Nur unter Windows.": "Windows only.",
      "Mit Tropfen verschlüsseln": "Encrypt with Tropfen",
      "Ordner mit Tropfen verschlüsseln": "Encrypt folder with Tropfen",
      "Mit Tropfen entschlüsseln": "Decrypt with Tropfen",
      Icon: "",
      "Doppelklick auf .trpf": "Double-click on .trpf",
      "Rechtsklick → Mit Tropfen verschlüsseln/entschlüsseln": "Right-click → Encrypt/decrypt with Tropfen",
      '@start "" {0} --oeffnen %1\r\n': "",
      "Senden an → Tropfen": "Send to → Tropfen",
      "Software\\Classes\\{0}\\shell\\open\\command": "",
      "TLabelframe.Label": "",
      Treeview: "",
      "Software\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize": "",
      Listbox: "",
      Canvas: "",
      Tk: "",
      Frame: "",
      "TROPFEN-UI: Seite verbunden ({0} Widgets)": "",
      Dateizugriff: "File access",
      "Tropfen kann – wie am PC – beliebige Dateien jeder Größe ver- und entschlüsseln und legt empfangene Dateien unter „Download“ ab. Dafür braucht Android die Erlaubnis „Zugriff auf alle Dateien“.\n\nJetzt in den Einstellungen erlauben?\n(Geht auch später in der Dateiauswahl über „Zugriff erlauben“.)": "Like on the PC, Tropfen can encrypt and decrypt any file of any size and stores received files under “Download”. For this Android needs the permission “Access to all files”.\n\nAllow it in the settings now?\n(Also possible later in the file picker via “Allow access”.)",
      "TROPFEN: Oberfläche läuft bereits – neue Seite wird verbunden": "",
      "Tropfen-Oberflaeche": "",
      "TROPFEN: Start der Oberfläche (Android API {0}, {1})": "",
      "TROPFEN: Oberfläche beendet": "",
      "TROPFEN-UI: gezeichnet ({0} Widgets, {1} Fenster sichtbar)": "",
      "„{0}“: höchstens {1} Regeln.": "“{0}”: at most {1} rules.",
      "Das ist keine Tropfen-Erweiterung.": "This is not a Tropfen extension.",
      "Diese Erweiterung braucht eine neuere Tropfen-Version.": "This extension needs a newer Tropfen version.",
      "„id“ fehlt oder ist ungültig (a–z, 0–9, - und _).": "“id” missing or invalid (a–z, 0–9, - and _).",
      "„textbausteine“: Kürzel (Buchstaben/Ziffern) -> Text.": "“textbausteine”: shortcut (letters/digits) -> text.",
      "„sprache“ ist keine Tropfen-Sprachdatei.": "“sprache” is not a Tropfen language file.",
      "„{0}“: jede Regel braucht „suche“ und „ersetze“ (Text).": "“{0}”: every rule needs “suche” and “ersetze” (text).",
      "„{0}“: Muster zu lang oder leer.": "“{0}”: pattern too long or empty.",
      "„{0}“: diese Schreibweise gibt es nicht in beiden Sprachen – bitte einfache Muster.": "“{0}”: this syntax does not exist in both languages – please use simple patterns.",
      "„{0}“: Muster ungültig ({1}).": "“{0}”: pattern invalid ({1}).",
      "Erweiterung ist kein gültiges JSON.": "Extension is not valid JSON.",
      "Kein PNG-Bild.": "Not a PNG image.",
      "PNG beschädigt.": "PNG damaged.",
      "Dieses PNG-Format wird nicht unterstützt (nur 8 Bit, ohne Interlace).": "This PNG format is not supported (8 bit only, no interlace).",
      "Bild zu groß.": "Image too large.",
      "PNG beschädigt (zu wenig Bilddaten).": "PNG damaged (too little image data).",
      "Bild zu klein: {0}×{1} fasst {2} Byte, gebraucht {3} – mindestens {4} Pixel.": "Image too small: {0}×{1} holds {2} bytes, {3} needed – at least {4} pixels.",
      "Verstecktes Bild beschädigt (Länge).": "Hidden image damaged (length).",
      "Verstecktes Bild beschädigt (Prüfsumme) – wurde das Bild verändert oder neu gespeichert?": "Hidden image damaged (checksum) – was the image modified or saved again?",
      "PNG beschädigt (Filter).": "PNG damaged (filter).",
      "PNG beschädigt (Palette fehlt).": "PNG damaged (palette missing).",
      "Stufe 2 und 3 brauchen XChaCha20-Poly1305 aus libsodium: pip install pynacl": "Stages 2 and 3 need XChaCha20-Poly1305 from libsodium: pip install pynacl",
      "Argon2id benötigt: pip install argon2-cffi  (oder: pip install cryptography)": "Argon2id required: pip install argon2-cffi  (or: pip install cryptography)",
      "XChaCha20-Poly1305 benötigt PyNaCl (libsodium): pip install pynacl": "XChaCha20-Poly1305 requires PyNaCl (libsodium): pip install pynacl",
      "secret/ad nur im cryptography-Backend": "",
      "AES-256-CTR: Schlüssel muss 32 Byte, IV 16 Byte lang sein.": "AES-256-CTR: key must be 32 bytes, IV 16 bytes long.",
      "AES-256-CTR (Stufe 3) benötigt: pip install cryptography": "AES-256-CTR (stage 3) requires: pip install cryptography",
      "scrypt fehlt (Python mit OpenSSL ≥ 1.1 oder: pip install cryptography)": "scrypt missing (Python with OpenSSL ≥ 1.1 or: pip install cryptography)",
      "Ungültiges QWERTZ32-Zeichen: {0}": "Invalid QWERTZ32 character: {0}",
      "Dateien: „Bis Stufe“ muss 2 oder 3 sein (Stufe 1 ist reine Textverschleierung).": "Files: “Up to stage” must be 2 or 3 (stage 1 is pure text obfuscation).",
      "Stufe 3 braucht AES-256: pip install cryptography": "Stage 3 needs AES-256: pip install cryptography",
      "Datei: Metadaten zu groß.": "File: metadata too large.",
      "Das ist keine Tropfen-Datei (.trpf): Kennung „TRPF“ fehlt.": "This is not a Tropfen file (.trpf): the “TRPF” marker is missing.",
      "Tropfen-Datei Version {0} wird nicht unterstützt.": "Tropfen file version {0} is not supported.",
      "Tropfen-Datei: Kopf beschädigt.": "Tropfen file: header damaged.",
      "Tropfen-Datei: Blockgröße ungültig (Kopf beschädigt).": "Tropfen file: block size invalid (header damaged).",
      "Tropfen-Datei: Kopf abgeschnitten.": "Tropfen file: header truncated.",
      "Tropfen-Datei: keine Metadaten (beschädigt).": "Tropfen file: no metadata (damaged).",
      "Tropfen-Datei ist abgeschnitten (Ende fehlt).": "Tropfen file is truncated (end missing).",
      "Tropfen-Datei: Blocklänge ungültig (Datei beschädigt).": "Tropfen file: block length invalid (file damaged).",
      "Tropfen-Datei: Metadaten unlesbar.": "Tropfen file: metadata unreadable.",
      "Tropfen-Datei: Daten nach dem Ende (verändert oder zusammengeklebt).": "Tropfen file: data after the end (modified or concatenated).",
      "Tropfen-Datei: Größe stimmt nicht (abgeschnitten oder verändert).": "Tropfen file: size does not match (truncated or modified).",
      "Tropfen-Datei: Block {0} ist beschädigt oder verändert (Prüfsumme falsch) – es wurde nichts gespeichert.": "Tropfen file: block {0} is damaged or modified (checksum wrong) – nothing was saved.",
      "Tropfen-Datei: mehr Daten als angegeben (verändert).": "Tropfen file: more data than declared (modified).",
      "Tropfen-Datei: Gesamtprüfung (HMAC-SHA-512) fehlgeschlagen – Datei verändert.": "Tropfen file: overall check (HMAC-SHA-512) failed – file modified.",
      " falsch, oder die Datei ist beschädigt.": " wrong, or the file is damaged.",
      "Tropfen-Datei: Prüfung fehlgeschlagen – ": "Tropfen file: check failed – ",
      "Master S2, Master S3 oder Zusatzschlüssel": "Master S2, master S3 or additional key",
      "Tropfen-Datei: Block zu groß (beschädigt).": "Tropfen file: block too large (damaged).",
      "Tropfen-Datei: Block {0} lässt sich nicht entpacken.": "Tropfen file: block {0} cannot be decompressed.",
      "Kein Ordner: {0}": "Not a folder: {0}",
      "Unsicherer Pfad im Ordner-Archiv: {0}": "Unsafe path in the folder archive: {0}",
      "Zielordner darf nicht im Quellordner liegen.": "The target folder must not be inside the source folder.",
      "Ordner hat sich während des Verschlüsselns verändert.": "The folder changed while it was being encrypted.",
      "Ordner entpacken: {0}": "Unpacking folder: {0}",
      "„{0}“ wurde während des Verschlüsselns kleiner – bitte erneut versuchen.": "“{0}” got smaller while it was being encrypted – please try again.",
      "Die gewählte Datei ist leer – als Zusatzschlüssel ungeeignet.": "The chosen file is empty – unsuitable as additional key.",
      "Zusatzschlüssel: nach „{0}“ dürfen nur Hex-Zeichen (0–9, a–f) folgen.": "Additional key: after “{0}” only hex characters (0–9, a–f) may follow.",
      "Zusatzschlüssel: nach „{0}“ müssen genau 128 Hex-Zeichen (64 Byte) folgen, gefunden: {1}.": "Additional key: after “{0}” exactly 128 hex characters (64 bytes) must follow, found: {1}.",
      "X25519: falsche Länge": "X25519: wrong length",
      "X25519: ungültiger öffentlicher Schlüssel": "X25519: invalid public key",
      "ML-KEM: falsche Schlüssellänge": "ML-KEM: wrong key length",
      "ML-KEM: falsche Kapsellänge": "ML-KEM: wrong capsule length",
      "Sitzungsschlüssel: falsche Länge": "Session key: wrong length",
      "ML-KEM: ungültiger Schlüssel": "ML-KEM: invalid key",
      "ML-KEM: ungültige Kapsel": "ML-KEM: invalid capsule",
      "ML-KEM: falsche Länge des privaten Schlüssels": "ML-KEM: wrong private key length",
      "ML-KEM: privater Schlüssel beschädigt": "ML-KEM: private key damaged",
      "Datum nicht lesbar: {0}\nErlaubt: YYYY-MM-DD oder DD.MM.YYYY (optional HH:MM[:SS])": "Date not readable: {0}\nAllowed: YYYY-MM-DD or DD.MM.YYYY (optionally HH:MM[:SS])",
      "Der Text enthält reservierte Tropfen-Symbole, die beim Decodieren nicht von verschlüsselten Zeichen unterscheidbar wären: ": "The text contains reserved Tropfen symbols that could not be told apart from encrypted characters when decoding: ",
      "Kalender ist aktiv, aber es ist kein Datum eingetragen.": "Calendar is active, but no date is entered.",
      "1c: ungültiger Digraph": "1c: invalid digraph",
      "1d: Struktur passt nicht": "1d: structure does not match",
      "S2: zu kurz": "S2: too short",
      "S3: Die Länge passt zu keinem S3-Text (falsche Stufe gewählt oder Daten unvollständig).": "S3: the length fits no S3 text (wrong stage chosen or data incomplete).",
      "S3: Salt-Kopien widersprechen sich (kein S3-Text oder stark beschädigt).": "S3: salt copies contradict each other (not an S3 text or badly damaged).",
      "S3: Prüfsumme (HMAC-SHA-512) passt nicht – Master S3 oder Zusatzschlüssel falsch, oder der Text wurde verändert/beschädigt.": "S3: checksum (HMAC-SHA-512) does not match – master S3 or additional key wrong, or the text was modified/damaged.",
      "S3: Innenformat ungültig.": "S3: inner format invalid.",
      "S3: HMAC stimmt, aber Poly1305 nicht – Daten gezielt manipuliert?": "S3: HMAC matches but Poly1305 does not – data deliberately manipulated?",
      "Automatischer Schlüsselbund nicht lesbar ({0}).": "Automatic keyring not readable ({0}).",
      "Im Audio wurde kein gültiger Schlüsselbund gefunden (alle Varianten und Mehrheitsentscheid geprüft).": "No valid keyring was found in the audio (all variants and majority vote checked).",
      " Letzter gefundener Rahmen war ungültig: {0}": " Last frame found was invalid: {0}",
      "Schlüsselbund unvollständig: Feld „{0}“ fehlt. Es wurde nichts übernommen.": "Keyring incomplete: field “{0}” is missing. Nothing was applied.",
      "Schlüsselbund: Feld „{0}“ muss Text sein. Es wurde nichts übernommen.": "Keyring: field “{0}” must be text. Nothing was applied.",
      "Das ist kein Tropfen-Schlüsselbund (Feld „format“ fehlt oder ist falsch).": "This is not a Tropfen keyring (field “format” missing or wrong).",
      "Schlüsselbund-Version {0} wird nicht unterstützt (3 oder 4).": "Keyring version {0} is not supported (3 or 4).",
      "Schlüsselbund zu groß für Audio.": "Keyring too large for audio.",
      "Selbsttest OFDM (Schlüsselbund) fehlgeschlagen.": "OFDM self-test (keyring) failed.",
      "Das ist kein Schlüsselbund (Datei viel zu groß).": "This is not a keyring (file far too large).",
      "Schlüsselbund: {0}": "Keyring: {0}",
      'Schlüsselbund: „kalender“ muss {"aktiv": true/false, "datum": "…"} sein.': 'Keyring: “kalender” must be {"aktiv": true/false, "datum": "…"}.',
      "Schlüsselbund: „audio“ braucht ganze Zahlen sr/bps und Zahlen f0/f1.": "Keyring: “audio” needs integers sr/bps and numbers f0/f1.",
      'Schlüsselbund: „audio.verfahren“ muss "bfsk" oder "ofdm" sein.': 'Keyring: “audio.verfahren” must be "bfsk" or "ofdm".',
      "Schlüsselbund ist kein gültiges JSON (Zeile {0}, Spalte {1}).": "Keyring is not valid JSON (line {0}, column {1}).",
      "entpackt zu groß oder unvollständig": "unpacked too large or incomplete",
      "Schlüsselbund (OFDM): Inhalt ungültig ({0}).": "Keyring (OFDM): content invalid ({0}).",
      "Schlüsselbund: Audio-Angaben ungültig ({0}).": "Keyring: audio settings invalid ({0}).",
      "Schlüsselbund-WAV: {0}": "Keyring WAV: {0}",
      "Diese WAV enthält eine OFDM-Nachricht oder einen Kanaltest, keinen Schlüsselbund – bitte über „Laden… (Text/WAV)“ bzw. „Kanaltest auswerten…“ öffnen.": "This WAV contains an OFDM message or a channel test, not a keyring – please open it via “Load… (text/WAV)” or “Evaluate channel test…”.",
      "{0} – Falls die WAV mit dem OFDM-Funkmodem erstellt wurde: {1}": "{0} – If the WAV was created with the OFDM radio modem: {1}",
      "Bitte einen Namen angeben (z. B. „Anna“ oder „Funkrunde Nord“).": "Please enter a name (e.g. “Anna” or “Radio group North”).",
      "Zu viele Daten für einen QR-Code ({0} Byte, höchstens {1}).": "Too much data for a QR code ({0} bytes, at most {1}).",
      "Bitte den Code zum QR eingeben (8 Zeichen).": "Please enter the code for the QR (8 characters).",
      "Dieser QR wurde auf diesem Gerät schon benutzt (jeder Einmal-QR gilt nur einmal).": "This QR has already been used on this device (every one-time QR works only once).",
      "Dieser QR ist abgelaufen – bitte beim Absender einen neuen zeigen lassen.": "This QR has expired – ask the sender to show a new one.",
      "Tropfen-QR: Inhalt ungültig.": "Tropfen QR: content invalid.",
      "Das ist kein Tropfen-QR.": "This is not a Tropfen QR.",
      "Tropfen-QR beschädigt oder unvollständig.": "Tropfen QR damaged or incomplete.",
      "Dieser QR ist mit einem Code geschützt – bitte den Code eingeben.": "This QR is protected with a code – please enter the code.",
      "Code falsch (oder der QR wurde verändert).": "Wrong code (or the QR was modified).",
      "Abgleich nicht möglich.": "Sync not possible.",
      "Sync-Datei beschädigt (Länge).": "Sync file damaged (length).",
      "Bitte ein Sync-Passwort angeben (auf allen Geräten dasselbe).": "Please enter a sync password (the same on all devices).",
      "Sync-Datei ist zu groß.": "Sync file is too large.",
      "Das ist keine Tropfen-Sync-Datei.": "This is not a Tropfen sync file.",
      "Sync-Datei-Version {0} wird nicht unterstützt – Tropfen aktualisieren.": "Sync file version {0} is not supported – update Tropfen.",
      "Sync-Datei: ungültige Schlüssel-Parameter.": "Sync file: invalid key parameters.",
      "Falsches Sync-Passwort (oder die Sync-Datei wurde verändert).": "Wrong sync password (or the sync file was modified).",
      "Sync-Inhalt ungültig.": "Sync content invalid.",
      "Sync-Datei beschädigt (Base64).": "Sync file damaged (Base64).",
      "Sync-Inhalt beschädigt.": "Sync content damaged.",
      "Keine Verbindung zu {0}: {1}": "No connection to {0}: {1}",
      "GitHub-Gist: Fehler {0} (Token/Gist-ID prüfen).": "GitHub gist: error {0} (check token/gist ID).",
      "GitHub-Gist: Speichern fehlgeschlagen ({0}).": "GitHub gist: saving failed ({0}).",
      "Repository bitte als „besitzer/name“ angeben.": "Please enter the repository as “owner/name”.",
      "GitHub-Repository: Fehler {0} (Token/Name prüfen).": "GitHub repository: error {0} (check token/name).",
      "GitHub-Repository: Speichern fehlgeschlagen ({0}).": "GitHub repository: saving failed ({0}).",
      "Server-Adresse muss mit http:// oder https:// beginnen.": "Server address must start with http:// or https://.",
      "Sync-Server: Fehler {0}.": "Sync server: error {0}.",
      "Sync-Server: Speichern fehlgeschlagen ({0}).": "Sync server: saving failed ({0}).",
      "Sync-Ordner nicht erreichbar: {0}": "Sync folder not reachable: {0}",
      "Update: Datei zu groß": "Update: file too large",
      "Update: kein passendes Paket mit Prüfsumme.": "Update: no matching package with checksum.",
      "Update: Prüfsumme stimmt nicht – nicht installiert.": "Update: checksum does not match – not installed.",
      "Auto-Suche erfolglos (Bit-Varianten, Offsets und Fehlerkorrekturen geprüft).": "Auto search unsuccessful (bit variants, offsets and error corrections checked).",
      "Zu wenige Bits für einen S2/S3-Text.": "Too few bits for an S2/S3 text.",
      "Zu wenige Bits.": "Too few bits.",
      "Audio: sr, bps, f0 und f1 müssen endliche Zahlen sein.": "Audio: sr, bps, f0 and f1 must be finite numbers.",
      "Audio: sr muss zwischen 1000 und {0} liegen, bps > 0.": "Audio: sr must be between 1000 and {0}, bps > 0.",
      "Audio: f0 und f1 müssen > 0 sein.": "Audio: f0 and f1 must be > 0.",
      "Audio: Frequenzen müssen unter sr/2 liegen.": "Audio: frequencies must be below sr/2.",
      "Audio: f0 und f1 müssen verschieden sein.": "Audio: f0 and f1 must be different.",
      "Audio: bps zu hoch für sr={0} (mind. 4 Samples pro Bit).": "Audio: bps too high for sr={0} (at least 4 samples per bit).",
      "Audio: Bei {0} bps müssen f0 und f1 mindestens {1} Hz auseinanderliegen (jetzt {2} Hz) – sonst ist die WAV nicht lesbar. Kleinere Bitrate wählen (höchstens {3} bps) oder die Töne weiter auseinander legen (z. B. f0 {4}, f1 {5} – beide unter sr/2 = {6}).": "Audio: at {0} bps, f0 and f1 must be at least {1} Hz apart (now {2} Hz) – otherwise the WAV is not readable. Choose a lower bit rate (at most {3} bps) or move the tones further apart (e.g. f0 {4}, f1 {5} – both below sr/2 = {6}).",
      "Audio: keine Bits.": "Audio: no bits.",
      "WAV zu kurz für diese Einstellungen.": "WAV too short for these settings.",
      "WAV zu kurz.": "WAV too short.",
      "WAV ist (fast) still.": "WAV is (almost) silent.",
      "Kein Signal gefunden.": "No signal found.",
      "Keine zwei getrennten Töne gefunden.": "No two separate tones found.",
      "Bit-Takt nicht erkennbar (zu wenige/zu unklare Wechsel).": "Bit clock not detectable (too few/too unclear transitions).",
      "Bit-Takt unsicher (Signal zu verrauscht/unregelmäßig).": "Bit clock uncertain (signal too noisy/irregular).",
      "Zu wenige Bits erkannt.": "Too few bits detected.",
      "Signalqualität zu niedrig ({0})": "Signal quality too low ({0})",
      "Steuerrahmen zu groß": "Control frame too large",
      "kein Steuerrahmen": "no control frame",
      "Aufnahme ist leer.": "Recording is empty.",
      "In der Aufnahme wurde kein Kanaltest-Rahmen gefunden (Aufnahme zu leise/gestört, abgeschnitten oder keine Kanaltest-WAV).": "No channel test frame was found in the recording (recording too quiet/disturbed, truncated or not a channel test WAV).",
      "Steuerrahmen: entpackt zu groß/unvollständig": "Control frame: unpacked too large/incomplete",
      "Fountain: Paketlänge passt nicht zur Sitzung": "Fountain: packet length does not match the session",
      "LDPC-Konstruktion: keine Zeile frei": "LDPC construction: no row free",
      "LDPC: {0} von {1} Codewörtern nicht korrigierbar – Signal zu schwach/gestört für diese Modulation/Coderate (Kanaltest machen, kleinere Stufe wählen, Pegel prüfen)": "LDPC: {0} of {1} code words not correctable – signal too weak/disturbed for this modulation/code rate (run a channel test, choose a lower level, check the level)",
      "Kein OFDM-Rahmen gefunden.": "No OFDM frame found.",
      "OFDM: Abtastrate sr muss eine ganze Zahl zwischen 8000 und 384000 sein.": "OFDM: sample rate sr must be an integer between 8000 and 384000.",
      "OFDM: keine Rahmen.": "OFDM: no frames.",
      "OFDM: unbekanntes Profil, Modulation oder Coderate.": "OFDM: unknown profile, modulation or code rate.",
      "OFDM: Pegel muss zwischen −40 und 0 dB liegen.": "OFDM: level must be between −40 and 0 dB.",
      "OFDM: Rahmen zu groß ({0} Byte, Grenze {1} KiB) – längere Nachrichten werden über eine Sitzung (mehrere Rahmen) gesendet.": "OFDM: frame too large ({0} bytes, limit {1} KiB) – longer messages are sent as a session (several frames).",
      "CRC-32 der Nutzdaten falsch (sehr unwahrscheinlich – Aufnahme stark gestört)": "CRC-32 of the payload wrong (very unlikely – recording badly disturbed)",
      "Unbekannte Funk-Art oder Stufe.": "Unknown radio mode or stage.",
      "Sitzungspaket: ungültige Kopfdaten": "Session packet: invalid header",
      "Sitzungspaket: Längenangaben widersprüchlich": "Session packet: contradictory length information",
      "Sitzung: zu groß ({0} KiB, Grenze {1} MiB) – über Funk wären das Stunden. Große Dateien besser als .trpf-Datei weitergeben.": "Session: too large ({0} KiB, limit {1} MiB) – over radio that would take hours. Better pass on large files as a .trpf file.",
      "Sitzungspaket widerspricht früheren Paketen derselben Sitzung": "Session packet contradicts earlier packets of the same session",
      "WAV zu groß ({0} MiB, Grenze {1} MiB).": "WAV too large ({0} MiB, limit {1} MiB).",
      "Keine gültige WAV-Datei (RIFF/WAVE).": "Not a valid WAV file (RIFF/WAVE).",
      "WAV: fmt- oder data-Chunk fehlt.": "WAV: fmt or data chunk missing.",
      "WAV: ungültige Formatangaben.": "WAV: invalid format information.",
      "WAV enthält keine Samples.": "WAV contains no samples.",
      "WAV: nicht unterstütztes Format (Tag {0}, {1} Bit).": "WAV: unsupported format (tag {0}, {1} bit).",
      "WAV: Float-Samples enthalten NaN/unendlich (Datei beschädigt).": "WAV: float samples contain NaN/infinity (file damaged).",
      "WAV: fmt-Chunk defekt oder abgeschnitten.": "WAV: fmt chunk defective or truncated.",
      "WAV: Blockgröße passt nicht zu Kanälen/Bits (Datei beschädigt?).": "WAV: block size does not match channels/bits (file damaged?).",
      "Eingabe zu groß (über 16 Mio. Zeichen).": "Input too large (over 16 million characters).",
      "Eingabe ist leer.": "Input is empty.",
      "Selbsttest S1 fehlgeschlagen – der Text wäre nicht exakt wiederherstellbar.": "Self-test S1 failed – the text would not be restorable exactly.",
      "S2: Prüfsumme (Poly1305) passt nicht – Master S2 falsch oder Text beschädigt (neues Format und Altformat 2.x geprüft).": "S2: checksum (Poly1305) does not match – master S2 wrong or text damaged (new format and old format 2.x checked).",
      "S1 passt weder im neuen noch im Altformat": "S1 fits neither the new nor the old format",
      "Eingabe-Format „Binär“: nur 0/1 und Leerraum erlaubt (mind. 8 Bits).": "Input format “Binary”: only 0/1 and whitespace allowed (at least 8 bits).",
      "Eingabe-Format „Binär“: Bits ergeben keinen gültigen UTF-8-Text (Anzahl muss ein Vielfaches von 8 sein).": "Input format “Binary”: the bits do not form valid UTF-8 text (count must be a multiple of 8).",
      "S3: Die Länge passt zu keinem S3-Format – vermutlich ein S2- oder S1-Text („Bis Stufe“ prüfen) oder der Text ist unvollständig.": "S3: the length fits no S3 format – probably an S2 or S1 text (check “Up to stage”) or the text is incomplete.",
      "S2: Text zu kurz (falsche Stufe gewählt oder unvollständig).": "S2: text too short (wrong stage chosen or incomplete).",
      "kein Altformat-Master": "no old-format master",
      "S3: Auto-Suche – Rechenbudget für weitere Salt-Varianten erschöpft.": "S3: auto search – computing budget for further salt variants exhausted.",
      "S3 (Altformat Tropfen 2.x, S6 v{0}): Prüfung fehlgeschlagen – Master S3 (alte Passphrase)/Zusatzschlüssel (alte Schlüsseldatei) falsch oder der Text wurde verändert/beschädigt.": "S3 (old format Tropfen 2.x, S6 v{0}): check failed – master S3 (old passphrase)/additional key (old key file) wrong or the text was modified/damaged.",
      "Weder S3 (die Länge passt zu keinem S3-Text) noch S2 ({0})": "Neither S3 (the length fits no S3 text) nor S2 ({0})",
      "OFDM: Abtastrate sr muss für Profil P{0} zwischen {1} und {2} liegen (jetzt {3}) – üblich: 48000.": "OFDM: sample rate sr must be between {1} and {2} for profile P{0} (now {3}) – usual: 48000.",
      "Selbsttest OFDM fehlgeschlagen – die WAV wäre nicht exakt lesbar.": "OFDM self-test failed – the WAV would not be readable exactly.",
      "Rahmenlänge muss zwischen 2 und 120 Sekunden liegen.": "Frame length must be between 2 and 120 seconds.",
      "„WAV max.“ muss 0 (keine Grenze) oder 5 … 3600 Sekunden sein.": "“WAV max.” must be 0 (no limit) or 5 … 3600 seconds.",
      "Zusatzpakete müssen zwischen 0 und 200 % liegen.": "Extra packets must be between 0 and 200 %.",
      "Nachschub: Anzahl Pakete ungültig.": "Top-up: number of packets invalid.",
      "Datei zu groß für den Funk ({0}, Grenze {1}) – lieber als .trpf-Datei verschlüsseln und anders weitergeben.": "File too large for radio ({0}, limit {1}) – better encrypt it as a .trpf file and pass it on another way.",
      "Verschlüsselte Datei zu groß für den Funk.": "Encrypted file too large for radio.",
      "Standard (öffentlich)": "Default (public)",
      ÖLLERS55: "",
      "⚠ diese Nachricht ging UNVERSCHLÜSSELT raus (Discord-Update? Tropfen konnte das Senden nicht abfangen)": "⚠ this message went out UNENCRYPTED (Discord update? Tropfen could not intercept sending)",
      "Klicken zum Speichern – oder auf den Desktop/in einen Ordner ziehen": "Click to save – or drag onto the desktop/into a folder",
      Direktnachricht: "Direct message",
      Kanal: "Channel",
      "Tropfen: nicht gesendet": "Tropfen: not sent",
      "Die Nachricht wurde NICHT gesendet (auch nicht unverschlüsselt): ": "The message was NOT sent (not even unencrypted): ",
      "Dein Text:": "Your text:",
      "Kopiert.": "Copied.",
      Kopieren: "Copy",
      "[Tropfen] sendMessage nicht gefunden": "",
      ", ein paar Sekunden": ", a few seconds",
      "🔒 Tropfen verschlüsselt (S{0}{1}) …": "🔒 Tropfen encrypting (S{0}{1}) …",
      "🔒 Lange Nachricht: in {0} Teilen gesendet.": "🔒 Long message: sent in {0} parts.",
      "Zu lang für eine bearbeitete Nachricht (Teile nur beim Senden).": "Too long for an edited message (parts only when sending).",
      "Bildunterschrift zu lang": "Caption too long",
      "🔑 {0} nutzt jetzt den Schlüsselbund „{1}“.": "🔑 {0} now uses the keyring “{1}”.",
      "kein Schlüsselbund": "no keyring",
      "🔒 Tropfen S{0} – entschlüssele …": "🔒 Tropfen S{0} – decrypting …",
      "trpf-meta trpf-s": "",
      "🔓 Tropfen S{0} · {1}": "🔓 Tropfen S{0} · {1}",
      "🔒 Tropfen{0} – {1}": "🔒 Tropfen{0} – {1}",
      "Schlüsselbund wählen …": "Choose keyring …",
      Nochmal: "Retry",
      "🔒 Tropfen S{0}": "",
      Entschlüsseln: "Decrypt",
      "📎 {0}: lade …": "📎 {0}: loading …",
      "🖼 {0}: kein Versteck": "🖼 {0}: nothing hidden",
      "📎 {0}: entschlüssele …": "📎 {0}: decrypting …",
      "kein Schlüsselbund passt": "no keyring matches",
      "💾 {0} speichern": "💾 Save {0}",
      "text/": "",
      "📎 {0}: {1} – nochmal": "📎 {0}: {1} – retry",
      "🔍 {0}: Versteck prüfen": "🔍 {0}: check for hidden file",
      "🔓 {0} entschlüsseln": "🔓 Decrypt {0}",
      "kein passender Schlüsselbund": "no matching keyring",
      "trpf-btn trpf-livebtn": "",
      "Tropfen Live-Link – Ton über ein virtuelles Kabel (wie die Live-Leiste der App)": "Tropfen Live Link – sound via a virtual cable (like the live bar of the app)",
      'form [class*="channelTextArea"]': "",
      'form [role="textbox"]': "",
      "Tropfen AN – S{0} mit „{1}“ (Klick: aus · Rechtsklick: Einstellungen)": "Tropfen ON – S{0} with “{1}” (click: off · right-click: settings)",
      "Tropfen AUS – Nachrichten gehen unverschlüsselt raus (Klick: an · Rechtsklick: Einstellungen)": "Tropfen OFF – messages go out unencrypted (click: on · right-click: settings)",
      "Erst einen Kanal öffnen.": "Open a channel first.",
      "Tropfen kann das Senden in dieser Discord-Version nicht abfangen – Verschlüsseln ist aus Sicherheitsgründen gesperrt. Entschlüsseln geht.": "Tropfen cannot intercept sending in this Discord version – encrypting is blocked for safety. Decrypting works.",
      "🔓 Tropfen aus – Nachrichten in diesem Kanal gehen unverschlüsselt raus.": "🔓 Tropfen off – messages in this channel go out unencrypted.",
      "Wähle den Schlüsselbund für diesen Kanal.": "Choose the keyring for this channel.",
      "🔒 Tropfen an – ACHTUNG: Standard-Schlüssel sind öffentlich. Für echte Geheimhaltung einen eigenen Schlüsselbund anlegen (Rechtsklick).": "🔒 Tropfen on – CAUTION: default keys are public. For real secrecy create your own keyring (right-click).",
      "🔒 Tropfen an – S{0} mit „{1}“.": "🔒 Tropfen on – S{0} with “{1}”.",
      Escape: "",
      "input[type=text],textarea": "",
      "Bitte einen Namen angeben.": "Please enter a name.",
      "Kein Schlüsselbund passt zu dieser Datei.": "No keyring matches this file.",
      "– automatisch (der passende wird gemerkt) –": "– automatic (the matching one is remembered) –",
      "Client-Mods wie BetterDiscord und Vencord verstoßen gegen die Discord-Nutzungsbedingungen. Gesperrt wird dafür selten – das Risiko trägst du.": "Client mods like BetterDiscord and Vencord violate the Discord Terms of Service. Bans for this are rare – the risk is yours.",
      "Die Standard-Schlüssel sind öffentlich (nur Tarnung). Für echte Geheimhaltung einen eigenen Schlüsselbund anlegen und nur persönlich/über den Schlüsseltausch weitergeben.": "The default keys are public (camouflage only). For real secrecy create your own keyring and only pass it on in person/via the key exchange.",
      "Die Verschlüsselung ist gegen Testvektoren und die Tropfen-App geprüft, aber nicht von unabhängiger Seite auditiert. Keine Gewähr (MIT-Lizenz).": "The encryption is checked against test vectors and the Tropfen app but has not been independently audited. No warranty (MIT license).",
      "Live-Link über Funkgeräte: Im Amateurfunk ist Verschlüsselung verboten; PMR446/Freenet/CB je nach Land eingeschränkt.": "Live Link over radios: encryption is forbidden in amateur radio; PMR446/Freenet/CB restricted depending on the country.",
      "Weitergabe/Nutzung in anderen Ländern: dort geltende Gesetze zu Verschlüsselung beachten.": "Passing on/using it in other countries: observe the local laws on encryption.",
      "text-align:right": "",
      Verstanden: "Got it",
      "{0} neu, {1} geändert, {2} gelöscht – {3} Schlüsselbunde auf allen Geräten.": "{0} new, {1} changed, {2} deleted – {3} keyrings on all devices.",
      "Abgleich läuft schon.": "Sync is already running.",
      "Diese Plugin-Version kann nicht ins Netz – bitte neu installieren.": "This plugin version cannot access the network – please reinstall.",
      "Bitte das Sync-Passwort eingeben.": "Please enter the sync password.",
      "⟳ Geräte-Sync: ": "⟳ Device sync: ",
      "Geräte-Sync: ": "Device sync: ",
      "← Zurück": "← Back",
      "Dieser Kanal": "This channel",
      " Meine Nachrichten hier verschlüsseln (🔒 in der Chat-Leiste)": " Encrypt my messages here (🔒 in the chat bar)",
      "Schlüsselbund:": "Keyring:",
      "Standard-Schlüssel sind öffentlich (stehen in der Tropfen-Hilfe) – nur Tarnung, keine Geheimhaltung.": "Default keys are public (they are in the Tropfen help) – camouflage only, no secrecy.",
      "📎 Datei verschlüsseln & senden …": "📎 Encrypt & send file …",
      "🖼 Datei im Bild verstecken & senden …": "🖼 Hide file in image & send …",
      "Live-Link (Ton über ein virtuelles Kabel)": "Live Link (sound via a virtual cable)",
      "📡 Live-Link öffnen …": "📡 Open Live Link …",
      "Wie die Live-Leiste der Tropfen-App: Tropfen sendet als „Mikrofon“ in Discord-Voice (über VB-CABLE) und hört mit – verbinden, Text und Dateien in beide Richtungen, mit der App oder einem anderen Plugin.": "Like the live bar of the Tropfen app: Tropfen sends as a “microphone” into Discord voice (via VB-CABLE) and listens – connect, text and files in both directions, with the app or another plugin.",
      "Dateien & Text": "Files & text",
      "📂 Datei entschlüsseln / verschlüsseln …": "📂 Decrypt / encrypt file …",
      "📝 Text ver-/entschlüsseln …": "📝 Encrypt/decrypt text …",
      "🔎 In entschlüsselten Nachrichten suchen …": "🔎 Search decrypted messages …",
      "Geräte-Sync": "Device sync",
      "⟳ Schlüsselbunde mit PC/Handy abgleichen …": "⟳ Sync keyrings with PC/phone …",
      "Zuletzt abgeglichen: ": "Last synced: ",
      "Noch nicht eingerichtet.": "Not set up yet.",
      "Schlüsselbunde (Personen)": "Keyrings (people)",
      öffentlich: "public",
      "Wirklich löschen?": "Really delete?",
      Löschen: "Delete",
      Bearbeiten: "Edit",
      "Einmal-QR: Schlüsselbund per Kamera an ein anderes Gerät geben": "One-time QR: give the keyring to another device via camera",
      Exportieren: "Export",
      "+ Neuer Schlüsselbund": "+ New keyring",
      "Importieren (Tropfen-.json) …": "Import (Tropfen .json) …",
      "Einfügen (JSON-Text oder QR-Link) …": "Paste (JSON text or QR link) …",
      "Gleiches Format wie die Tropfen-App (gespeicherte Personen in %APPDATA%\\Tropfen\\schluesselbuende). ": "Same format as the Tropfen app (saved people in %APPDATA%\\Tropfen\\schluesselbuende). ",
      "Wie in der App unverschlüsselt gespeichert. Schlüssel nie über Discord schicken – persönlich, per USB oder per Tropfen-Tausch.": "Stored unencrypted, like in the app. Never send keys via Discord – in person, via USB or via the Tropfen exchange.",
      "S3 – höchste Sicherheit (Standard, ein paar Sekunden je Nachricht)": "S3 – highest security (default, a few seconds per message)",
      "S2 – schnell, stark": "S2 – fast, strong",
      "S1 – nur Tarnung": "S1 – camouflage only",
      "automatisch (jetzt {0})": "automatic (now {0})",
      "2000 Zeichen (normal)": "2000 characters (normal)",
      "4000 Zeichen (Nitro)": "4000 characters (Nitro)",
      "automatisch (wie Discord)": "automatic (like Discord)",
      "Das ist keine Tropfen-Sprachdatei.": "This is not a Tropfen language file.",
      "Sprache „{0}“ geladen.": "Language “{0}” loaded.",
      "Sprachdatei laden …": "Load language file …",
      Entfernen: "Remove",
      "Erweiterung „{0}“ geladen.": "Extension “{0}” loaded.",
      "🧩 Erweiterung laden …": "🧩 Load extension …",
      "Textbausteine, Ersetzungen und Sprachen – eine JSON-Datei, gleich wie in der Tropfen-App (docs/ERWEITERUNGEN.md im Repository). Erweiterungen enthalten keinen Programmcode.": "Text snippets, replacements and languages – one JSON file, the same as in the Tropfen app (docs/ERWEITERUNGEN.md in the repository). Extensions contain no program code.",
      Einstellungen: "Settings",
      "Sprache / Language:": "Sprache / Language:",
      "Nachrichtenlänge:": "Message length:",
      "Empfangene Tropfen-Nachrichten automatisch entschlüsseln": "Decrypt received Tropfen messages automatically",
      "Passt der Kanal-Schlüsselbund nicht: alle anderen probieren": "If the channel keyring does not fit: try all others",
      "Geheimtext unter der entschlüsselten Nachricht klein machen": "Make the ciphertext under the decrypted message small",
      "Farbigen Rand ums Eingabefeld zeigen, solange verschlüsselt wird (mit Stufe und Schlüsselbund)": "Show a colored border around the input field while encrypting (with stage and keyring)",
      "Stufe und Schlüsselbund an jeder entschlüsselten Nachricht anzeigen": "Show stage and keyring on every decrypted message",
      "Entschlüsselte Nachrichten für die Suche merken (nur verschlüsselt gespeichert)": "Remember decrypted messages for search (stored encrypted only)",
      "eigener Thread (Discord bleibt flüssig)": "own thread (Discord stays smooth)",
      "Hauptthread – S3 nur auf Klick": "main thread – S3 only on click",
      "Rechenwerk: {0} · {1}. ": "Engine: {0} · {1}. ",
      "Erwähnungen, Emoji-Kürzel und Links wirken in verschlüsselten Nachrichten nicht. Client-Mods verstoßen gegen die Discord-Nutzungsbedingungen.": "Mentions, emoji shortcodes and links do not work in encrypted messages. Client mods violate the Discord Terms of Service.",
      "„{0}“ bearbeiten": "Edit “{0}”",
      "Neuer Schlüsselbund": "New keyring",
      "Name (Person oder Gruppe)": "Name (person or group)",
      "z. B. Anna": "e.g. Anna",
      "Master S1": "",
      "Master S2": "",
      "Master S3": "",
      "Zusatzschlüssel (Text, hex:… oder datei:…)": "Additional key (text, hex:… or datei:…)",
      " Kalender aktiv": " Calendar active",
      "Kalender-Datum (YYYY-MM-DD oder TT.MM.JJJJ, nur wenn aktiv)": "Calendar date (YYYY-MM-DD or DD.MM.YYYY, only when active)",
      "🎲 Alles zufällig erzeugen": "🎲 Generate everything randomly",
      "prüfe …": "checking …",
      "Tropfen-Schluesselbund": "",
      "„{0}“ gespeichert.": "“{0}” saved.",
      '{"format": "Tropfen-Schluesselbund", …} – oder Einmal-QR-Link': '{"format": "Tropfen-Schluesselbund", …} – or one-time QR link',
      "Name (falls nicht im JSON)": "Name (if not in the JSON)",
      "Code zum QR (8 Zeichen)": "Code for the QR (8 characters)",
      "Schlüsselbund einfügen": "Paste keyring",
      "„{0}“ übernommen.": "“{0}” applied.",
      "▦ Einmal-QR – ": "▦ One-time QR – ",
      "Klartext zum Verschlüsseln – oder Tropfen-Text (S1/S2/S3) zum Entschlüsseln": "Plain text to encrypt – or Tropfen text (S1/S2/S3) to decrypt",
      Ergebnis: "Result",
      "Text ver-/entschlüsseln": "Encrypt/decrypt text",
      "Erst Text eingeben.": "Enter text first.",
      "verschlüssele (S{0}) …": "encrypting (S{0}) …",
      "🔒 S{0} mit „{1}“ – {2} Zeichen, in der Tropfen-App lesbar.": "🔒 S{0} with “{1}” – {2} characters, readable in the Tropfen app.",
      "🔒 Verschlüsseln": "🔒 Encrypt",
      "Erst Tropfen-Text einfügen.": "Paste Tropfen text first.",
      "entschlüssele …": "decrypting …",
      "Kein Schlüsselbund passt.": "No keyring matches.",
      Fehler: "Error",
      "🔓 Entschlüsseln": "🔓 Decrypt",
      "Ergebnis kopieren": "Copy result",
      "trpf-box wait": "",
      Dateien: "Files",
      "Entschlüsseln (.trpf von der Tropfen-App oder aus Discord)": "Decrypt (.trpf from the Tropfen app or from Discord)",
      "🔓 {0}: entschlüssele …": "🔓 {0}: decrypting …",
      "trpf-box err": "",
      "📂 .trpf-Datei wählen & entschlüsseln …": "📂 Choose & decrypt .trpf file …",
      Verschlüsseln: "Encrypt",
      "🔒 {0}: verschlüssele (S{1}) …": "🔒 {0}: encrypting (S{1}) …",
      "🔒 {0}.trpf gespeichert (S{1}, „{2}“, {3}).": "🔒 {0}.trpf saved (S{1}, “{2}”, {3}).",
      "🔒 Datei wählen, verschlüsseln & speichern …": "🔒 Choose, encrypt & save file …",
      Ordner: "Folder",
      "📁 {0}: {1} Dateien packen & verschlüsseln (S{2}) …": "📁 {0}: packing & encrypting {1} files (S{2}) …",
      "Ordner (tar)": "Folder (tar)",
      "📁 {0}.trpf gespeichert ({1} Dateien, S{2}, {3}) – die Tropfen-App packt ihn wieder als Ordner aus.": "📁 {0}.trpf saved ({1} files, S{2}, {3}) – the Tropfen app unpacks it as a folder again.",
      "📁 Ordner wählen, verschlüsseln & speichern …": "📁 Choose, encrypt & save folder …",
      "📎 … und gleich in den Chat legen": "📎 … and put it into the chat right away",
      "Nur Datei (exportieren / importieren)": "File only (export / import)",
      "GitHub-Token bzw. Server-Token": "GitHub token or server token",
      "leer = neu anlegen": "empty = create new",
      "auf allen Geräten gleich": "the same on all devices",
      "Adresse:": "Address:",
      "PC, Handy und Discord teilen einen verschlüsselten Tresor mit deinen gespeicherten Schlüsselbunden – Änderungen und Löschungen wandern mit. Am Ablageort liegen nur verschlüsselte Daten. In der Tropfen-App: „⟳ Geräte-Sync…“ mit demselben Ort und Passwort. (Cloud-Ordner wie OneDrive kann Discord nicht selbst lesen – dafür in der App den Ordner nehmen und hier Gist/Server, oder Datei exportieren/importieren.)": "PC, phone and Discord share an encrypted vault with your saved keyrings – changes and deletions are carried over. Only encrypted data is stored at the location. In the Tropfen app: “⟳ Device sync…” with the same location and password. (Discord cannot read cloud folders like OneDrive itself – use the folder in the app and gist/server here, or export/import the file.)",
      " Passwort hier merken (wie die Schlüsselbunde unverschlüsselt im Discord-Speicher)": " Remember the password here (unencrypted in Discord's storage, like the keyrings)",
      " beim Start und nach jeder Änderung automatisch abgleichen": " sync automatically at start and after every change",
      "Bei „Nur Datei“ die Knöpfe Exportieren/Importieren nehmen.": "With “File only” use the Export/Import buttons.",
      "Gleiche ab … (Schlüssel aus dem Passwort ableiten, Ablage lesen/schreiben)": "Syncing … (deriving the key from the password, reading/writing the storage)",
      " Gist-ID für die anderen Geräte: {0}": " Gist ID for the other devices: {0}",
      "Exportiere …": "Exporting …",
      "✓ tropfen-sync.trps gespeichert – auf dem anderen Gerät importieren (gleiches Passwort).": "✓ tropfen-sync.trps saved – import it on the other device (same password).",
      "Tresor exportieren …": "Export vault …",
      "Bitte das Sync-Passwort des anderen Geräts eingeben.": "Please enter the sync password of the other device.",
      "Importiere …": "Importing …",
      "Tresor importieren …": "Import vault …",
      'Suchbegriff …  ("genaue Worte", -ohne, kanal:name, von:1.1.2026, bis:31.1.2026)': 'Search term …  ("exact words", -without, kanal:name, von:1.1.2026, bis:31.1.2026)',
      "Springen ging nicht – Kanal öffnen und hochscrollen.": "Jumping did not work – open the channel and scroll up.",
      Enter: "",
      "{0}{1} Treffer · {2} Nachrichten im Index": "{0}{1} hits · {2} messages in the index",
      "{0} entschlüsselte Nachrichten im Index.": "{0} decrypted messages in the index.",
      "Wirklich den ganzen Index löschen?": "Really delete the whole index?",
      "Index löschen": "Delete index",
      "🔎 Suchen": "🔎 Search",
      "Gemerkt wird jede Nachricht, die Tropfen entschlüsselt hat – gespeichert nur verschlüsselt mit dem jeweiligen Schlüsselbund, höchstens ": "Every message Tropfen has decrypted is remembered – stored only encrypted with the respective keyring, at most ",
      " Nachrichten.": " messages.",
      "Das Merken ist in den Einstellungen ausgeschaltet – gesucht wird nur im bisherigen Index.": "Remembering is turned off in the settings – only the existing index is searched.",
      "{0} Schlüsselbund{1} übernommen.": "{0} keyring{1} applied.",
      "Jetzt das Tarn-Bild wählen (Foto o. Ä.) – Abbrechen = schlichtes Farbbild.": "Now choose the cover image (photo or similar) – Cancel = plain colored image.",
      "Hochladen ging nicht automatisch – das Bild wurde gespeichert, bitte in den Chat ziehen.": "Upload did not work automatically – the image was saved, please drag it into the chat.",
      "🖼 {0} liegt im Chat bereit – mit Enter senden. Empfänger: „🔍 Versteck prüfen“ unter dem Bild.": "🖼 {0} is ready in the chat – press Enter to send. Recipient: “🔍 check for hidden file” below the image.",
      "Hochladen ging nicht automatisch – die .trpf-Datei wurde gespeichert, bitte in den Chat ziehen.": "Upload did not work automatically – the .trpf file was saved, please drag it into the chat.",
      "📎 {0} liegt im Chat bereit – mit Enter senden.": "📎 {0} is ready in the chat – press Enter to send.",
      "Datei: ": "File: ",
      "Tropfen: Senden ließ sich nicht einbinden (Discord-Update?) – Entschlüsseln geht trotzdem.": "Tropfen: sending could not be hooked (Discord update?) – decrypting still works.",
      "text/plain": "",
      " Byte": " bytes",
      "nicht ersetzbar: ": "not replaceable: ",
      "Discord / Sprach-Chat (Opus) – Standard": "Discord / voice chat (Opus) – default",
      "Kabel ohne Codec (direkt, breit)": "Cable without codec (direct, wide)",
      "Walkie-Talkie": "",
      "frei (alle Stufen)": "free (all levels)",
      "Audio-Eingang ist hier nicht verfügbar.": "Audio input is not available here.",
      "Kein Zugriff auf den Eingang ({0}). Discord/Windows muss dem Plugin das Aufnahmegerät erlauben.": "No access to the input ({0}). Discord/Windows must allow the plugin to use the recording device.",
      "Ausgang „Senden an“ ließ sich nicht wählen ({0}).": "Output “Send to” could not be selected ({0}).",
      Eingang: "Input",
      Ausgang: "Output",
      "Gegenstelle: ": "Other side: ",
      "Live-Funk (S{0} · {1}): ": "Live radio (S{0} · {1}): ",
      "💾 {0} ({1} Byte) speichern": "💾 Save {0} ({1} bytes)",
      "Datei empfangen: ": "File received: ",
      "📡 Datei ": "📡 File ",
      "Tempo jetzt: {0} kbit/s": "Speed now: {0} kbit/s",
      " (Stufe {0})": " (stage {0})",
      "Qualitätstest: ich sende jetzt mit {0} kbit/s.": "Quality test: I now send with {0} kbit/s.",
      "Abgebrochen: {0}": "Cancelled: {0}",
      "Vergleichscode: ": "Comparison code: ",
      " – auf beiden Seiten gleich? ({0})": " – the same on both sides? ({0})",
      "Gespeichert als Schlüsselbund „{0}“ – beim nächsten Mal ohne Code.": "Saved as keyring “{0}” – next time without code.",
      "Code stimmt – Schlüsselbund merken": "Code matches – remember keyring",
      "Getrennt (Code stimmte nicht).": "Disconnected (code did not match).",
      "Code stimmt nicht – trennen": "Code does not match – disconnect",
      "noch kein Messwert": "no measurement yet",
      "Konstellation ({0}-QAM, entzerrt)": "Constellation ({0}-QAM, equalized)",
      Signalqualität: "Signal quality",
      "{0} Signal {1}": "{0} signal {1}",
      " · Reserve {0} dB": " · margin {0} dB",
      "▾ weniger": "▾ less",
      "▸ Details": "▸ Details",
      "Tempo (kbit/s)": "Speed (kbit/s)",
      Konstellation: "Constellation",
      "{0} h {1} min": "",
      Empfangen: "Received",
      Gesendet: "Sent",
      "Tropfen Live-Link": "",
      "✓ fertig": "✓ done",
      "{0} % · {1}/{2} · {3}/s · noch {4}": "{0} % · {1}/{2} · {3}/s · {4} left",
      "hört zu (nicht verbunden)": "listening (not connected)",
      "ruft …": "calling …",
      "antwortet …": "answering …",
      "verbindet …": "connecting …",
      "verbunden ✓": "connected ✓",
      " · {0} kbit/s": "",
      " · Vollduplex": " · full duplex",
      "Eingang {0} dBFS": "Input {0} dBFS",
      "■ Stop": "",
      "Live-Link braucht einen eigenen Rechen-Thread (Web Worker) – den erlaubt diese Discord-Version nicht.": "Live Link needs its own computing thread (Web Worker) – this Discord version does not allow it.",
      "Live an – {0} Hz, Schlüsselbund „{1}“ (Kennung {2}). Andere Seite: auch Live an, dann „Verbinden“.": "Live on – {0} Hz, keyring “{1}” (ID {2}). Other side: also live on, then “Connect”.",
      "⚠ Ausgang nicht gewählt – Ton geht an den Standard-Lautsprecher.": "⚠ Output not chosen – sound goes to the default speaker.",
      "⚠ Standard-Schlüsselbund ist öffentlich – für Geheimes eigenen Bund wählen oder Schlüsseltausch erlauben.": "⚠ The default keyring is public – choose your own keyring for secrets or allow the key exchange.",
      "Live-Link: ": "",
      "Standard-Aufnahmegerät": "Default recording device",
      "Standard-Wiedergabegerät": "Default playback device",
      "Senden an (virtuelles Kabel, z. B. „CABLE Input“):": "Send to (virtual cable, e.g. “CABLE Input”):",
      "Hören von (was Discord abspielt, z. B. „Stereomix“ oder ein zweites Kabel):": "Listen from (what Discord plays, e.g. “Stereo Mix” or a second cable):",
      "Strecke:": "Link:",
      " Schlüssel beim Verbinden tauschen, wenn die Gegenstelle einen anderen Bund hat": " Exchange keys when connecting if the other side has a different keyring",
      " Discord-Audiofilter beim Start automatisch aus und beim Stopp wieder an": " Turn Discord audio filters off automatically at start and back on at stop",
      "▶ Live starten": "▶ Start live",
      "Discord-Sprache dafür einstellen": "Set up Discord voice for this",
      "🧭 Einrichtungshilfe (Schleifentest)": "🧭 Setup help (loop test)",
      "„Senden an“ wie oben. „Prüfen über“: wo das Gesendete wieder ankommt – beim virtuellen Kabel „CABLE Output“. Tropfen spielt 2 Sekunden Prüftöne und hört mit (gleicher Test wie in der Tropfen-App).": "“Send to” as above. “Check via”: where the sent audio arrives again – with the virtual cable “CABLE Output”. Tropfen plays 2 seconds of test tones and listens (same test as in the Tropfen app).",
      "Kein virtuelles Kabel gefunden. Am PC: in der Tropfen-App „Als Spiel-Mikrofon…“ (installiert VB-CABLE) – oder VB-CABLE von vb-audio.com.": "No virtual cable found. On the PC: in the Tropfen app “As game microphone…” (installs VB-CABLE) – or VB-CABLE from vb-audio.com.",
      "Echounterdrückung aus": "Echo cancellation off",
      "Rauschunterdrückung aus": "Noise suppression off",
      "Krisp aus": "Krisp off",
      "automatische Verstärkung aus": "Automatic gain off",
      Eingabegerät: "Input device",
      "Discord-Spracheinstellungen wiederhergestellt (wie vor dem Live-Start).": "Discord voice settings restored (as before the live start).",
      "Eingabegerät = {0}": "Input device = {0}",
      "Prüfen in Discord → Einstellungen → Sprache & Video: Eingabegerät „CABLE Output“, Eingabemodus Sprachaktivierung mit niedriger, fester Empfindlichkeit, Rauschunterdrückung/Echo/automatische Verstärkung AUS.": "Check in Discord → Settings → Voice & Video: input device “CABLE Output”, input mode voice activity with low, fixed sensitivity, noise suppression/echo/automatic gain OFF.",
      "Discord eingestellt: ": "Discord set up: ",
      "Discord-Sprache eingestellt (": "Discord voice set up (",
      " Punkte).": " points).",
      "Bitte von Hand einstellen – siehe Live-Fenster.": "Please set it manually – see the live window.",
      "Erst „Live starten“.": "First “Start live”.",
      "Ich: ": "Me: ",
      "Ich (Live-Funk an alle): ": "Me (live radio to everyone): ",
      "Verschlüsselt (S{0}, {1} Byte) – Probe, dann Daten; wer Live an hat, bestätigt.": "Encrypted (S{0}, {1} bytes) – probe, then data; whoever has live on confirms.",
      "Datei {0} ({1} Byte) wird über die Verbindung gesendet …": "File {0} ({1} bytes) is being sent over the connection …",
      "Datei {0} verschlüsselt ({1} Byte) – Live-Funk an alle …": "File {0} encrypted ({1} bytes) – live radio to everyone …",
      "Nachricht (verbunden: an die Gegenstelle · sonst Live-Funk an alle)": "Message (connected: to the other side · otherwise live radio to everyone)",
      "📡 Tropfen Live-Link": "",
      "Fenster schließen (Live läuft weiter)": "Close window (live keeps running)",
      "Ton-Verbindung wie die Live-Leiste der Tropfen-App: Tropfen sendet in ein virtuelles Kabel (Discord-Mikrofon = „CABLE Output“) und hört, was Discord abspielt. Gegenstelle: Tropfen-App (Live an) oder dieses Plugin.": "Sound connection like the live bar of the Tropfen app: Tropfen sends into a virtual cable (Discord microphone = “CABLE Output”) and listens to what Discord plays. Other side: Tropfen app (live on) or this plugin.",
      "text-align:center;margin:8px 0": "",
      "text-align:center;font:14px monospace;margin:4px 0": "",
      "trpf-note note": "",
      "Zeigt den Schlüsselbund als QR-Code. Das andere Gerät scannt ihn mit der Kamera (öffnet Tropfen Web) oder fügt den Link in Tropfen ein. Jedes Gerät nimmt ihn nur einmal an; nach Ablauf ist er ungültig.": "Shows the keyring as a QR code. The other device scans it with the camera (opens Tropfen Web) or pastes the link into Tropfen. Each device accepts it only once; after it expires it is invalid.",
      " zusätzlich mit Code schützen (Code mündlich sagen)": " additionally protect with a code (say the code aloud)",
      "Tropfen3.6/Link|": "",
      "Nachricht zu groß – als Datei senden.": "Message too large – send it as a file.",
      "Datei zu groß für das Plugin (Grenze 64 MiB).": "File too large for the plugin (limit 64 MiB).",
      "X25519, ohne Post-Quanten-Schutz": "X25519, without post-quantum protection",
      "Abgelehnt: die Gegenstelle hat einen ANDEREN Schlüsselbund (ihre Kennung {0}, meine {1}).{2} Entweder beide denselben Schlüsselbund wählen oder auf beiden Seiten den Schlüsseltausch erlauben.": "Rejected: the other side has a DIFFERENT keyring (their ID {0}, mine {1}).{2} Either choose the same keyring on both sides or allow the key exchange on both sides.",
      "Verbindungsversuch mit einem ANDEREN Schlüsselbund abgelehnt (Kennung der Gegenstelle {0}, meine {1}).": "Connection attempt with a DIFFERENT keyring rejected (other side's ID {0}, mine {1}).",
      "die Nachricht": "the message",
      "Die Gegenstelle antwortet nicht (dort Live-Funk mit Empfang an? Lautstärke, Kabel, Discord-Einstellungen?).": "The other side does not answer (live radio with receiving on there? Volume, cable, Discord settings?).",
      "sende robuster": "sending more robustly",
      "Rahmen zu lang für den Live-Empfang ({0} s).": "Frame too long for live receiving ({0} s).",
      "Auto-Rate: keine Einstellung sicher – versuche die robusteste (P0, QPSK 1/2).": "Auto rate: no setting safe – trying the most robust one (P0, QPSK 1/2).",
      "Empfehlung der Gegenstelle, {0} kbit/s": "Recommendation of the other side, {0} kbit/s",
      "Live bereit – Schlüsselbund „{0}“, Kennung {1}, {2} Hz.": "Live ready – keyring “{0}”, ID {1}, {2} Hz.",
      "Live-Funk-Nachricht empfangen, aber kein Schlüsselbund passt (": "Live radio message received, but no keyring matches (",
      "Datei zu groß für Live-Funk (Grenze 4 MiB).": "File too large for live radio (limit 4 MiB).",
      "Tropfen/qr1|{0}|{1}": "",
      "Tropfen-QR: unbekannte Version – Tropfen aktualisieren.": "Tropfen QR: unknown version – update Tropfen.",
      "Sync: ungültige Zahl.": "Sync: invalid number.",
      "bund:": "",
      "Ein anderes Gerät hat gleichzeitig gespeichert – nochmal …": "Another device saved at the same time – again …",
      "Bearer ": "",
      "Tropfen-Sync (verschlüsselt)": "Tropfen sync (encrypted)",
      "Bitte einen Ablageort wählen.": "Please choose a storage location.",
      "Arbeitsspeicher reicht nicht": "Not enough memory",
      "datei:": "",
      "Kalender ist aktiv, aber das Datum ist nicht lesbar (YYYY-MM-DD oder DD.MM.YYYY).": "Calendar is active, but the date is not readable (YYYY-MM-DD or DD.MM.YYYY).",
      "Kalender: ungültiges Datum.": "Calendar: invalid date.",
      "S2: Prüfung fehlgeschlagen – Master S2 falsch oder Text beschädigt.": "S2: check failed – master S2 wrong or text damaged.",
      "S2: Innenformat ungültig (UTF-8)": "S2: inner format invalid (UTF-8)",
      "S3: Die Länge passt zu keinem S3-Text.": "S3: the length fits no S3 text.",
      "S3: Prüfsumme (HMAC-SHA-512) passt nicht – Master S3 oder Zusatzschlüssel falsch, oder der Text wurde verändert.": "S3: checksum (HMAC-SHA-512) does not match – master S3 or additional key wrong, or the text was modified.",
      "Schlüsselbund ist kein gültiges JSON.": "Keyring is not valid JSON.",
      "Schlüsselbund unvollständig: Feld „{0}“ fehlt.": "Keyring incomplete: field “{0}” is missing.",
      "Schlüsselbund: Feld „{0}“ muss Text sein.": "Keyring: field “{0}” must be text.",
      "Schlüsselbund: „kalender“ ungültig.": "Keyring: “kalender” invalid.",
      "S2 stimmt, aber S1 passt nicht – Master S1 oder Kalender falsch.": "S2 matches but S1 does not – master S1 or calendar wrong.",
      "Passt zu keinem Schlüssel dieses Schlüsselbunds (S1/S2/S3).": "Matches none of the keys of this keyring (S1/S2/S3).",
      "Kein Tropfen-Text.": "Not a Tropfen text.",
      "Tropfen3.4/Datei": "",
      "Block zu groß (beschädigt).": "Block too large (damaged).",
      "Dateien: Stufe 2 oder 3.": "Files: stage 2 or 3.",
      "Tropfen-Datei: Blockgröße ungültig.": "Tropfen file: block size invalid.",
      "Tropfen-Datei: Block {0} ist beschädigt oder verändert (Prüfsumme falsch).": "Tropfen file: block {0} is damaged or modified (checksum wrong).",
      "automatisch (alle probieren)": "automatic (try all)",
      "#text": "",
      "Einmal-QR-Link einfügen …": "Paste one-time QR link …",
      "„{0}“ übernommen ({1}).": "“{0}” applied ({1}).",
      "QR übernehmen": "Apply QR",
      "📝 Text": "📝 Text",
      "📂 Dateien": "📂 Files",
      "🔑 Schlüsselbunde": "🔑 Keyrings",
      "⟳ Sync": "",
      "ℹ Info": "",
      "Text zum Verschlüsseln – oder Tropfen-Text zum Entschlüsseln einfügen": "Text to encrypt – or paste Tropfen text to decrypt",
      "S3 – höchste Sicherheit": "S3 – highest security",
      "Schlüsselbund ": "Keyring ",
      "Verschlüssele …": "Encrypting …",
      "🔒 S{0} mit „{1}“.": "🔒 S{0} with “{1}”.",
      " Achtung: Standard-Schlüssel sind öffentlich.": " Caution: default keys are public.",
      "Entschlüssele …": "Decrypting …",
      "Zwischenablage nicht lesbar – bitte einfügen (Strg+V).": "Clipboard not readable – please paste (Ctrl+V).",
      "📋 Aus Zwischenablage entschlüsseln": "📋 Decrypt from clipboard",
      "Entschlüsseln (.trpf)": "Decrypt (.trpf)",
      "💾 speichern": "💾 save",
      "Fertig.": "Done.",
      "📂 .trpf wählen …": "📂 Choose .trpf …",
      "🔒 {0}.trpf gespeichert ({1}).": "🔒 {0}.trpf saved ({1}).",
      "🔒 Dateien wählen & verschlüsseln …": "🔒 Choose & encrypt files …",
      "📁 {0}: {1} Dateien packen …": "📁 {0}: packing {1} files …",
      "🔒 Ordner „{0}“ → {1}.trpf ({2} Dateien, {3}). Die Tropfen-App packt ihn beim Entschlüsseln wieder aus.": "🔒 Folder “{0}” → {1}.trpf ({2} files, {3}). The Tropfen app unpacks it again when decrypting.",
      "📁 Ordner wählen & verschlüsseln …": "📁 Choose & encrypt folder …",
      "🖼 Im Bild verstecken": "🖼 Hide in image",
      "Jetzt das Tarn-Bild wählen – Abbrechen = schlichtes Farbbild.": "Now choose the cover image – Cancel = plain colored image.",
      "🖼 {0} im Bild {1} versteckt ({2}).": "🖼 {0} hidden in the image {1} ({2}).",
      "🖼 Datei wählen & im Bild verstecken …": "🖼 Choose file & hide in image …",
      "Name (Person/Gruppe)": "Name (person/group)",
      "Zusatzschlüssel S3": "Additional key S3",
      "🎲 Zufällig": "🎲 Random",
      "„{0}“ gespeichert ({1}).": "“{0}” saved ({1}).",
      "+ Neu": "+ New",
      "{0} Schlüsselbund(e) importiert.": "{0} keyring(s) imported.",
      "Importieren (.json) …": "Import (.json) …",
      "öffentlich – nur Tarnung": "public – camouflage only",
      "„{0}“ löschen?": "Delete “{0}”?",
      "Schlüsselbunde liegen nur in diesem Browser (unverschlüsselt, wie in der App). Mit „⟳ Sync“ auf allen Geräten gleich halten.": "Keyrings are stored only in this browser (unencrypted, like in the app). Keep them the same on all devices with “⟳ Sync”.",
      Token: "",
      "GitHub-Token ": "GitHub token ",
      "Gist-ID ": "Gist ID ",
      "Repository ": "Repository ",
      "Adresse ": "Address ",
      "Token ": "Token ",
      "Ein verschlüsselter Tresor für PC, Handy, Discord und Browser. Am Ablageort liegen nur verschlüsselte Daten (Argon2id + XChaCha20-Poly1305).": "One encrypted vault for PC, phone, Discord and browser. Only encrypted data is stored at the location (Argon2id + XChaCha20-Poly1305).",
      "Ablageort ": "Location ",
      "Sync-Passwort ": "Sync password ",
      " Passwort in diesem Browser merken": " Remember the password in this browser",
      " automatisch abgleichen (beim Öffnen und nach Änderungen)": " sync automatically (when opening and after changes)",
      "Bei „Nur Datei“ Exportieren/Importieren nehmen.": "With “File only” use Export/Import.",
      "Gleiche ab …": "Syncing …",
      "Sync-Passwort fehlt.": "Sync password missing.",
      "✓ tropfen-sync.trps gespeichert.": "✓ tropfen-sync.trps saved.",
      "automatisch (wie der Browser)": "automatic (like the browser)",
      "🧩 Erweiterungen": "🧩 Extensions",
      "Sprache / Language": "Sprache / Language",
      "Tropfen Web": "",
      "Alles läuft in deinem Browser – nichts wird an einen Server geschickt (außer beim Sync an den Ablageort, den du wählst, und dort nur verschlüsselt). Funktioniert auch offline, wenn die Seite einmal geladen war; „Zum Startbildschirm hinzufügen“ installiert sie wie eine App.": "Everything runs in your browser – nothing is sent to a server (except during sync to the location you choose, and only encrypted there). Works offline once the page has been loaded; “Add to home screen” installs it like an app.",
      "Gleiche Formate wie die Tropfen-App (PC/Android) 3.9 und das Discord-Plugin 1.4: Text S1/S2/S3, Dateien .trpf, Schlüsselbunde .json, Sync-Tresor .trps.": "Same formats as the Tropfen app (PC/Android) 3.9 and the Discord plugin 1.4: text S1/S2/S3, files .trpf, keyrings .json, sync vault .trps.",
      "Hinweise: Standard-Schlüssel sind öffentlich (nur Tarnung). Die Verschlüsselung ist geprüft, aber nicht unabhängig auditiert – keine Gewähr (MIT-Lizenz). Live-Funk/Direktverbindung über Ton gibt es in der App und im Discord-Plugin.": "Notes: default keys are public (camouflage only). The encryption is checked but not independently audited – no warranty (MIT license). Live radio/direct link over sound is available in the app and the Discord plugin.",
      "Quelltext & Downloads auf GitHub": "Source code & downloads on GitHub",
      "⟳ Sync: ": "",
      "Sync: ": "",
      "Anna & Bert": "",
      "Gemeinsamer Schlüsselbund · Fingerabdruck ": "Shared keyring · fingerprint ",
      "⏳ verschlüssele (S": "⏳ encrypting (S",
      "Anna: ": "",
      "Bert: ": "",
      "Tropfen: Text und Dateien verschlüsseln (S1/S2/S3), Schlüsselbunde, Geräte-Sync – im Browser, offline-fähig.": "Tropfen: encrypt text and files (S1/S2/S3), keyrings, device sync – in the browser, works offline.",
      "Verschlüsselung · S1 S2 S3 · offline": "Encryption · S1 S2 S3 · offline",
      Demo: "",
      "Lade …": "Loading …",
      "Tropfen Demo": "",
      "Tropfen – Demo": "",
      "zur Web-App": "to the web app",
      "Anna und Bert haben einen gemeinsamen Schlüsselbund (hier gerade zufällig erzeugt). Was Anna schreibt, wird": "Anna and Bert share a keyring (randomly generated just now). What Anna writes is",
      "in ihrem Browser": "in her browser",
      "verschlüsselt –\nin der Mitte siehst du, was ein Chat-Dienst wie Discord zu sehen bekommt. Bert entschlüsselt es bei sich. Probier es aus, auch mit S1/S2/S3.": "encrypted –\nin the middle you see what a chat service like Discord gets to see. Bert decrypts it on his side. Try it, also with S1/S2/S3.",
      Stufe: "Stage",
      Anna: "",
      "Nachricht an Bert": "Message to Bert",
      Bert: "",
      "Nachricht an Anna": "Message to Anna",
      "Was der Chat-Dienst sieht": "What the chat service sees",
      "Läuft komplett im Browser. Gleiche Formate wie die Tropfen-App, das Discord-Plugin und die Web-App.": "Runs entirely in the browser. Same formats as the Tropfen app, the Discord plugin and the web app.",
      "Mit Tropfen ver-/entschlüsseln": "Encrypt/decrypt with Tropfen",
      "Encrypt/decrypt with Tropfen": "",
      "🔓 Tropfen": "",
      "Verschlüsseln setzt das Ergebnis ins Textfeld ein.": "Encrypting puts the result into the text field.",
      "1/3 (am robustesten)": "1/3 (most robust)",
      "Tarn-Bild wählen (Foto: JPG, PNG, WebP …) – Abbrechen = schlichtes Farbbild": "Choose cover picture (photo: JPG, PNG, WebP …) – Cancel = plain colour picture",
      Bilder: "Pictures",
      "🔊 Sprachnachricht empfangen – wird abgespielt (gespeichert: {0}).": "🔊 Voice message received – playing (saved: {0}).",
      "🎙 Sprechen (halten)": "🎙 Talk (hold)",
      Sprachnachricht: "Voice message",
      "Erst Live einschalten („Empfang starten“) oder verbinden – dann sprechen.": "Switch Live on first (“Start receiving”) or connect – then talk.",
      "🔴 Aufnahme … (loslassen = senden)": "🔴 Recording … (release = send)",
      "Sprachnachricht zu kurz (mindestens ½ Sekunde sprechen) – nichts gesendet.": "Voice message too short (talk at least ½ second) – nothing sent.",
      "🎙 Sprachnachricht ({0} s) geht über den Live-Funk an alle, die zuhören …": "🎙 Voice message ({0} s) goes out over Live radio to everyone listening …",
      "⏹ Senden (antippen)": "⏹ Send (tap)",
      "⚠ Mikrofon: {0}": "⚠ Microphone: {0}",
      "⚠ Sprachnachricht: {0}": "⚠ Voice message: {0}",
      "⚠ Sprachnachricht ließ sich nicht abspielen: {0}": "⚠ Voice message could not be played: {0}",
      "🎙 Sprachnachricht ({0} s, {1}) wird gesendet …": "🎙 Voice message ({0} s, {1}) is being sent …",
      "🔊 Sprachnachricht wird abgespielt.": "🔊 Playing voice message.",
      "loslassen = senden": "release = send",
      "antippen = senden": "tap = send",
      "Senden (Schlüssel und „Bis Stufe“ wie im Hauptfenster)": "Send (keys and “Up to stage” as in the main window)",
      "Nachricht:": "Message:",
      "Erst „Live verbinden“ – dann sprechen.": "First “Connect live” – then talk.",
      "🎙 Sprachnachricht wird gesendet – die Gegenstelle hört sie gleich automatisch.": "🎙 Voice message is being sent – the other side will hear it automatically.",
      "🔊 Sprachnachricht der Gegenstelle – wird abgespielt (gespeichert: ": "🔊 Voice message from the other side – playing (saved: ",
      "Dieses Bildformat kann Tropfen hier nicht lesen – bitte ein PNG-Bild wählen (oder ohne eigenes Bild: dann nimmt Tropfen ein schlichtes Farbbild).": "Tropfen cannot read this picture format here – please choose a PNG picture (or no picture: then Tropfen uses a plain colour picture).",
      "Datei zu groß für ein Bild ({0} Byte) – lieber „Datei verschlüsseln…“.": "File too large for a picture ({0} bytes) – better use “Encrypt file…”.",
      "Datei zu groß für ein Bild ({0} Byte) – lieber „Datei verschlüsseln“.": "File too large for a picture ({0} bytes) – better use “Encrypt file”.",
      "Dieses Bild lässt sich nicht lesen ({0}).": "This picture cannot be read ({0}).",
      "Dieses Bild lässt sich nicht lesen.": "This picture cannot be read.",
      "WAV-Format wird für Sprachnachrichten nicht unterstützt.": "This WAV format is not supported for voice messages.",
      "Keine WAV-Datei.": "Not a WAV file.",
      "WAV unvollständig.": "WAV incomplete.",
      "Die Aufnahme ist leer.": "The recording is empty.",
      "🖼 Tarn-Bild": "🖼 Cover picture",
      "Datei: {0}. In welchem Bild soll sie versteckt werden? (Foto, JPG, PNG, WebP … – zu kleine Bilder werden automatisch vergrößert)": "File: {0}. Which picture should hide it? (photo, JPG, PNG, WebP … – pictures that are too small are enlarged automatically)",
      "🖼 Bild wählen …": "🖼 Choose picture …",
      "Ohne eigenes Bild (Farbbild)": "No own picture (colour picture)",
      "▶ nochmal": "▶ again",
      "🔊 Sprachnachricht der Gegenstelle – ": "🔊 Voice message from the other side – ",
      "🔊 Sprachnachricht": "🔊 Voice message",
      "⚠ Sprachnachricht ließ sich nicht abspielen: ": "⚠ Voice message could not be played: ",
      "Fehlerschutz (beide Richtungen):": "Error protection (both directions):",
      "{0} ({1} Byte) wird über die Verbindung gesendet …": "{0} ({1} bytes) is being sent over the connection …",
      "{0} verschlüsselt ({1} Byte) – Live-Funk an alle …": "{0} encrypted ({1} bytes) – Live radio to everyone …",
      "Gedrückt halten und sprechen – beim Loslassen geht die Sprachnachricht verschlüsselt raus (kurz antippen: an/aus)": "Hold and talk – on release the voice message goes out encrypted (short tap: on/off)",
      "⚠ Sprachnachricht: ": "⚠ Voice message: ",
      "🎙 Sprachnachricht ({0} s)": "🎙 Voice message ({0} s)",
      "⚠ Mikrofon: ": "⚠ Microphone: ",
      "🖼 Tarn-Bild wählen …": "🖼 Choose cover picture …",
      "{0}: jetzt das Tarn-Bild wählen (Foto, JPG, PNG …) – oder ohne eigenes Bild.": "{0}: now choose the cover picture (photo, JPG, PNG …) – or no own picture.",
      "🔴 {0} s – loslassen = senden": "🔴 {0} s – release = send",
      "🔴 {0} s – antippen = senden": "🔴 {0} s – tap = send",
      "Kapitel:": "Chapter:",
      "Suchen:": "Search:",
      Suchen: "Search",
      "nicht gefunden": "not found",
      "{0} Zeilen – Enter = weiter": "{0} lines – Enter = next",
      "↑ Inhalt": "↑ Contents",
      "Die Datei wird verschlüsselt und unsichtbar in ein Foto eingebaut (JPG, PNG, WebP … – das Ergebnis ist ein PNG; zu kleine Bilder werden vergrößert). Im Chat sieht man nur ein Foto. Öffnen: oben bei „Entschlüsseln“ das Bild wählen.": "The file is encrypted and hidden invisibly inside a photo (JPG, PNG, WebP … – the result is a PNG; pictures that are too small are enlarged). The chat only shows a photo. To open it, choose the picture under “Decrypt” above.",
      "ML-KEM-{0} nicht verfügbar": "ML-KEM-{0} not available"
    }
  };

  // src/lang/index.js
  BUILTIN.en = en_default;

  // src/stego.js
  var import_pako6 = __toESM(require_pako(), 1);
  var MAGIC = [84, 82, 83, 71];
  var SIG = [137, 80, 78, 71, 13, 10, 26, 10];
  var StegoError = class extends Error {
    constructor(m) {
      super(m);
      this.kind = "stego";
    }
  };
  var CRC = (() => {
    const t = new Uint32Array(256);
    for (let n = 0; n < 256; n++) {
      let c = n;
      for (let k = 0; k < 8; k++) c = c & 1 ? 3988292384 ^ c >>> 1 : c >>> 1;
      t[n] = c >>> 0;
    }
    return t;
  })();
  function crc322(b, c = 4294967295) {
    for (let i = 0; i < b.length; i++) c = CRC[(c ^ b[i]) & 255] ^ c >>> 8;
    return c >>> 0;
  }
  var u323 = (b, o) => (b[o] << 24 | b[o + 1] << 16 | b[o + 2] << 8 | b[o + 3]) >>> 0;
  var put32 = (v) => [v >>> 24 & 255, v >>> 16 & 255, v >>> 8 & 255, v & 255];
  var isPng = (d) => SIG.every((v, i) => d[i] === v);
  function paeth(a, b, c) {
    const p = a + b - c, pa = Math.abs(p - a), pb = Math.abs(p - b), pc = Math.abs(p - c);
    return pa <= pb && pa <= pc ? a : pb <= pc ? b : c;
  }
  function pngRead(d) {
    if (!isPng(d)) throw new StegoError("Kein PNG-Bild.");
    let pos = 8, hdr = null, plte = null, trns = null;
    const idat = [];
    while (pos + 8 <= d.length) {
      const n = u323(d, pos), typ = String.fromCharCode(...d.subarray(pos + 4, pos + 8)), body = d.subarray(pos + 8, pos + 8 + n);
      pos += 12 + n;
      if (typ === "IHDR") hdr = { w: u323(body, 0), h: u323(body, 4), depth: body[8], ctype: body[9], inter: body[12] };
      else if (typ === "IDAT") idat.push(body);
      else if (typ === "PLTE") plte = body;
      else if (typ === "tRNS") trns = body;
      else if (typ === "IEND") break;
    }
    if (!hdr) throw new StegoError("PNG beschädigt.");
    const { w, h: h2, depth, ctype, inter } = hdr;
    if (depth !== 8 || inter !== 0 || ![0, 2, 3, 4, 6].includes(ctype)) throw new StegoError("Dieses PNG-Format wird nicht unterstützt (nur 8 Bit, ohne Interlace).");
    if (w * h2 > 4e7) throw new StegoError("Bild zu groß.");
    const ch = { 0: 1, 2: 3, 3: 1, 4: 2, 6: 4 }[ctype], stride = w * ch;
    const all = new Uint8Array(idat.reduce((a, b) => a + b.length, 0));
    let k = 0;
    for (const b of idat) {
      all.set(b, k);
      k += b.length;
    }
    const raw = import_pako6.default.inflate(all);
    if (raw.length < h2 * (stride + 1)) throw new StegoError("PNG beschädigt (zu wenig Bilddaten).");
    const px = new Uint8Array(w * h2 * 4);
    let prev = new Uint8Array(stride);
    k = 0;
    for (let y = 0; y < h2; y++) {
      const f = raw[k], line = raw.slice(k + 1, k + 1 + stride);
      k += stride + 1;
      if (f === 1) for (let i = ch; i < stride; i++) line[i] = line[i] + line[i - ch] & 255;
      else if (f === 2) for (let i = 0; i < stride; i++) line[i] = line[i] + prev[i] & 255;
      else if (f === 3) for (let i = 0; i < stride; i++) line[i] = line[i] + ((i >= ch ? line[i - ch] : 0) + prev[i] >> 1) & 255;
      else if (f === 4) for (let i = 0; i < stride; i++) line[i] = line[i] + paeth(i >= ch ? line[i - ch] : 0, prev[i], i >= ch ? prev[i - ch] : 0) & 255;
      else if (f !== 0) throw new StegoError("PNG beschädigt (Filter).");
      const o = y * w * 4;
      for (let x = 0; x < w; x++) {
        let r, g, b, a = 255;
        if (ctype === 6) {
          r = line[4 * x];
          g = line[4 * x + 1];
          b = line[4 * x + 2];
          a = line[4 * x + 3];
        } else if (ctype === 2) {
          r = line[3 * x];
          g = line[3 * x + 1];
          b = line[3 * x + 2];
        } else if (ctype === 0) {
          r = g = b = line[x];
        } else if (ctype === 4) {
          r = g = b = line[2 * x];
          a = line[2 * x + 1];
        } else {
          if (!plte) throw new StegoError("PNG beschädigt (Palette fehlt).");
          const i = line[x];
          r = plte[3 * i];
          g = plte[3 * i + 1];
          b = plte[3 * i + 2];
          a = trns && i < trns.length ? trns[i] : 255;
        }
        px[o + 4 * x] = r;
        px[o + 4 * x + 1] = g;
        px[o + 4 * x + 2] = b;
        px[o + 4 * x + 3] = a;
      }
      prev = line;
    }
    return { w, h: h2, px };
  }
  function pngWrite(w, h2, px) {
    const stride = w * 4, raw = new Uint8Array(h2 * (stride + 1));
    for (let y = 0; y < h2; y++) {
      raw[y * (stride + 1)] = 2;
      for (let i = 0; i < stride; i++) raw[y * (stride + 1) + 1 + i] = px[y * stride + i] - (y ? px[(y - 1) * stride + i] : 0) & 255;
    }
    const chunk = (t, b) => {
      const tb = new Uint8Array(4 + b.length);
      tb.set([...t].map((c) => c.charCodeAt(0)));
      tb.set(b, 4);
      return [...put32(b.length), ...tb, ...put32(crc322(tb) ^ 4294967295)];
    };
    const ihdr = new Uint8Array([...put32(w), ...put32(h2), 8, 6, 0, 0, 0]), z = import_pako6.default.deflate(raw, { level: 9 });
    const parts = [SIG, chunk("IHDR", ihdr), chunk("IDAT", z), chunk("IEND", new Uint8Array(0))];
    const out = new Uint8Array(parts.reduce((a, p) => a + p.length, 0));
    let k = 0;
    for (const p of parts) {
      out.set(p, k);
      k += p.length;
    }
    return out;
  }
  var capacity = (w, h2) => Math.max(0, Math.floor(w * h2 * 3 / 8) - 12);
  function fit(img, nBytes) {
    const need = Math.floor((nBytes + 12) * 8 / 3) + 1;
    if (img.w * img.h >= need) return img;
    const k = Math.ceil(Math.sqrt(need / (img.w * img.h))), w = img.w * k, h2 = img.h * k;
    if (w * h2 > 4e7) throw new StegoError(`Datei zu groß für ein Bild (${nBytes} Byte) – lieber „Datei verschlüsseln“.`);
    const px = new Uint8Array(w * h2 * 4);
    for (let y = 0; y < h2; y++) {
      const sy = Math.floor(y / k) * img.w;
      for (let x = 0; x < w; x++) {
        const s = 4 * (sy + Math.floor(x / k)), o = 4 * (y * w + x);
        px[o] = img.px[s];
        px[o + 1] = img.px[s + 1];
        px[o + 2] = img.px[s + 2];
        px[o + 3] = img.px[s + 3];
      }
    }
    return { w, h: h2, px };
  }
  function embed(img, data, strict = false) {
    if (!strict) img = fit(img, data.length);
    const { w, h: h2 } = img, px = new Uint8Array(img.px);
    if (data.length > capacity(w, h2)) throw new StegoError(`Bild zu klein: ${w}×${h2} fasst ${capacity(w, h2)} Byte, gebraucht ${data.length} – mindestens ${Math.floor((data.length + 12) * 8 / 3) + 1} Pixel.`);
    const c = crc322(data) ^ 4294967295;
    const pay = new Uint8Array(12 + data.length);
    pay.set(MAGIC);
    pay.set(put32(data.length), 4);
    pay.set(data, 8);
    pay.set(put32(c >>> 0), 8 + data.length);
    let bit = 0;
    for (const byte of pay) for (let k = 7; k >= 0; k--) {
      const p = Math.floor(bit / 3), i = 4 * p + bit % 3;
      px[i] = px[i] & 254 | byte >> k & 1;
      bit++;
    }
    return pngWrite(w, h2, px);
  }
  function readBytes(px, startBit, n) {
    const out = new Uint8Array(n);
    let bit = startBit;
    for (let j = 0; j < n; j++) {
      let v = 0;
      for (let k = 0; k < 8; k++) {
        v = v << 1 | px[4 * Math.floor(bit / 3) + bit % 3] & 1;
        bit++;
      }
      out[j] = v;
    }
    return out;
  }
  function extract(png) {
    let img;
    try {
      img = pngRead(png);
    } catch {
      return null;
    }
    const { w, h: h2, px } = img;
    if (w * h2 * 3 < 96) return null;
    const head = readBytes(px, 0, 8);
    if (!MAGIC.every((v, i) => head[i] === v)) return null;
    const n = u323(head, 4);
    if (n > capacity(w, h2)) throw new StegoError("Verstecktes Bild beschädigt (Länge).");
    const body = readBytes(px, 64, n + 4), data = body.slice(0, n);
    if ((crc322(data) ^ 4294967295) >>> 0 !== u323(body, n)) throw new StegoError("Verstecktes Bild beschädigt (Prüfsumme) – wurde das Bild verändert oder neu gespeichert?");
    return data;
  }
  function cover(nBytes) {
    const need = Math.floor((nBytes + 12) * 8 / 3) + 1;
    let w = 640, h2 = 360;
    while (w * h2 < need) {
      w = Math.floor(w * 1.25) + 1;
      h2 = Math.floor(h2 * 1.25) + 1;
    }
    const px = new Uint8Array(w * h2 * 4);
    for (let y = 0; y < h2; y++) for (let x = 0; x < w; x++) {
      const o = 4 * (y * w + x);
      px[o] = 40 + Math.floor(120 * x / w);
      px[o + 1] = 90 + Math.floor(100 * y / h2);
      px[o + 2] = 200 - Math.floor(80 * x / w);
      px[o + 3] = 255;
    }
    return { w, h: h2, px };
  }
  async function imageFromFile(bytes, type) {
    if (isPng(bytes)) {
      try {
        return pngRead(bytes);
      } catch {
      }
    }
    const bmp = await createImageBitmap(new Blob([bytes], { type: type || "image/*" }));
    const c = typeof OffscreenCanvas !== "undefined" ? new OffscreenCanvas(bmp.width, bmp.height) : Object.assign(document.createElement("canvas"), { width: bmp.width, height: bmp.height });
    const g = c.getContext("2d");
    g.drawImage(bmp, 0, 0);
    const px = new Uint8Array(g.getImageData(0, 0, bmp.width, bmp.height).data.buffer.slice(0));
    for (let i = 3; i < px.length; i += 4) px[i] = 255;
    return { w: bmp.width, h: bmp.height, px };
  }

  // src/qr.js
  var ECC_PER_BLOCK = [
    -1,
    10,
    16,
    26,
    18,
    24,
    16,
    18,
    22,
    22,
    26,
    30,
    22,
    22,
    24,
    24,
    28,
    28,
    26,
    26,
    26,
    26,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28,
    28
  ];
  var NUM_BLOCKS = [
    -1,
    1,
    1,
    1,
    2,
    2,
    4,
    4,
    4,
    5,
    5,
    5,
    8,
    9,
    9,
    10,
    10,
    11,
    13,
    14,
    16,
    17,
    17,
    18,
    20,
    21,
    23,
    25,
    26,
    28,
    29,
    31,
    33,
    35,
    37,
    38,
    40,
    43,
    45,
    47,
    49
  ];
  function rawModules(v) {
    let r = (16 * v + 128) * v + 64;
    if (v >= 2) {
      const n = Math.floor(v / 7) + 2;
      r -= (25 * n - 10) * n - 55;
      if (v >= 7) r -= 36;
    }
    return r;
  }
  var dataCodewords = (v) => Math.floor(rawModules(v) / 8) - ECC_PER_BLOCK[v] * NUM_BLOCKS[v];
  var capacity2 = (v) => Math.floor((dataCodewords(v) * 8 - 4 - (v <= 9 ? 8 : 16)) / 8);
  function mul(x, y) {
    let z = 0;
    for (let i = 7; i >= 0; i--) {
      z = z << 1 ^ (z >>> 7) * 285;
      z ^= (y >>> i & 1) * x;
    }
    return z & 255;
  }
  function divisor(deg) {
    const r = new Array(deg - 1).fill(0).concat([1]);
    let root = 1;
    for (let k = 0; k < deg; k++) {
      for (let j = 0; j < deg; j++) {
        r[j] = mul(r[j], root);
        if (j + 1 < deg) r[j] ^= r[j + 1];
      }
      root = mul(root, 2);
    }
    return r;
  }
  function remainder(data, div) {
    const r = new Array(div.length).fill(0);
    for (const b of data) {
      const f = b ^ r.shift();
      r.push(0);
      div.forEach((c, i) => {
        r[i] ^= mul(c, f);
      });
    }
    return r;
  }
  function alignPositions(v) {
    if (v === 1) return [];
    const n = Math.floor(v / 7) + 2, step = Math.floor((v * 8 + n * 3 + 5) / (n * 4 - 4)) * 2, size = v * 4 + 17;
    const r = [];
    for (let i = 0; i < n - 1; i++) r.push(size - 7 - i * step);
    r.push(6);
    return r.reverse();
  }
  function codewords(data, v) {
    const bits = [];
    const put = (x, n) => {
      for (let i = n - 1; i >= 0; i--) bits.push(x >>> i & 1);
    };
    put(4, 4);
    put(data.length, v <= 9 ? 8 : 16);
    for (const b of data) put(b, 8);
    const cap = dataCodewords(v) * 8;
    put(0, Math.min(4, cap - bits.length));
    put(0, (8 - bits.length % 8) % 8);
    for (let pad = 236; bits.length < cap; pad ^= 236 ^ 17) put(pad, 8);
    const dc = [];
    for (let i = 0; i < bits.length; i += 8) dc.push(bits.slice(i, i + 8).reduce((a, b) => a * 2 + b, 0));
    const nb = NUM_BLOCKS[v], ecl = ECC_PER_BLOCK[v], raw = Math.floor(rawModules(v) / 8), nshort = nb - raw % nb, slen = Math.floor(raw / nb);
    const div = divisor(ecl), blocks = [];
    let k = 0;
    for (let i = 0; i < nb; i++) {
      let d = dc.slice(k, k + slen - ecl + (i < nshort ? 0 : 1));
      k += d.length;
      const e = remainder(d, div);
      if (i < nshort) d = d.concat([0]);
      blocks.push(d.concat(e));
    }
    const out = [];
    for (let i = 0; i < blocks[0].length; i++) blocks.forEach((b, j) => {
      if (i !== slen - ecl || j >= nshort) out.push(b[i]);
    });
    return out;
  }
  var MASKS = [
    (x, y) => (x + y) % 2 === 0,
    (x, y) => y % 2 === 0,
    (x, y) => x % 3 === 0,
    (x, y) => (x + y) % 3 === 0,
    (x, y) => (Math.floor(x / 3) + Math.floor(y / 2)) % 2 === 0,
    (x, y) => x * y % 2 + x * y % 3 === 0,
    (x, y) => (x * y % 2 + x * y % 3) % 2 === 0,
    (x, y) => ((x + y) % 2 + x * y % 3) % 2 === 0
  ];
  var Q2 = class {
    constructor(v) {
      this.v = v;
      this.s = v * 4 + 17;
      this.m = Array.from({ length: this.s }, () => new Array(this.s).fill(false));
      this.f = Array.from({ length: this.s }, () => new Array(this.s).fill(false));
    }
    setf(x, y, d) {
      this.m[y][x] = !!d;
      this.f[y][x] = true;
    }
    functions() {
      const s = this.s;
      for (let i = 0; i < s; i++) {
        this.setf(6, i, i % 2 === 0);
        this.setf(i, 6, i % 2 === 0);
      }
      for (const [cx, cy] of [[3, 3], [s - 4, 3], [3, s - 4]])
        for (let dy = -4; dy <= 4; dy++) for (let dx = -4; dx <= 4; dx++) {
          const x = cx + dx, y = cy + dy, d = Math.max(Math.abs(dx), Math.abs(dy));
          if (x >= 0 && x < s && y >= 0 && y < s) this.setf(x, y, d !== 2 && d !== 4);
        }
      const al = alignPositions(this.v), n = al.length;
      for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
        if (i === 0 && j === 0 || i === 0 && j === n - 1 || i === n - 1 && j === 0) continue;
        for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) this.setf(al[i] + dx, al[j] + dy, Math.max(Math.abs(dx), Math.abs(dy)) !== 1);
      }
      this.formatBits(0);
      if (this.v >= 7) {
        let r = this.v;
        for (let k = 0; k < 12; k++) r = r << 1 ^ (r >>> 11) * 7973;
        const bits = this.v << 12 | r;
        for (let i = 0; i < 18; i++) {
          const b = bits >>> i & 1, a = s - 11 + i % 3, c = Math.floor(i / 3);
          this.setf(a, c, b);
          this.setf(c, a, b);
        }
      }
    }
    formatBits(mask) {
      const d = 0 << 3 | mask;
      let r = d;
      for (let k = 0; k < 10; k++) r = r << 1 ^ (r >>> 9) * 1335;
      const bits = (d << 10 | r) ^ 21522, g = (i) => bits >>> i & 1, s = this.s;
      for (let i = 0; i < 6; i++) this.setf(8, i, g(i));
      this.setf(8, 7, g(6));
      this.setf(8, 8, g(7));
      this.setf(7, 8, g(8));
      for (let i = 9; i < 15; i++) this.setf(14 - i, 8, g(i));
      for (let i = 0; i < 8; i++) this.setf(s - 1 - i, 8, g(i));
      for (let i = 8; i < 15; i++) this.setf(8, s - 15 + i, g(i));
      this.setf(8, s - 8, true);
    }
    place(cw) {
      const s = this.s, n = cw.length * 8;
      let i = 0;
      for (let right = s - 1; right >= 1; right -= 2) {
        if (right === 6) right = 5;
        for (let vert = 0; vert < s; vert++) for (let j = 0; j < 2; j++) {
          const x = right - j, up = (right + 1 & 2) === 0, y = up ? s - 1 - vert : vert;
          if (!this.f[y][x] && i < n) {
            this.m[y][x] = (cw[i >>> 3] >>> 7 - (i & 7) & 1) === 1;
            i++;
          }
        }
      }
    }
    mask(k) {
      const fn = MASKS[k];
      for (let y = 0; y < this.s; y++) for (let x = 0; x < this.s; x++) if (!this.f[y][x] && fn(x, y)) this.m[y][x] = !this.m[y][x];
    }
    penalty() {
      const s = this.s, m = this.m;
      let p = 0;
      const lines = [];
      for (let y = 0; y < s; y++) lines.push(m[y]);
      for (let x = 0; x < s; x++) lines.push(m.map((r) => r[x]));
      for (const line of lines) {
        let run = 0, prev = null;
        for (const v of line) {
          if (v === prev) run++;
          else {
            if (run >= 5) p += 3 + run - 5;
            run = 1;
            prev = v;
          }
        }
        if (run >= 5) p += 3 + run - 5;
        const st = line.map((v) => v ? "1" : "0").join("");
        for (const pat of ["10111010000", "00001011101"]) {
          let i = st.indexOf(pat);
          while (i >= 0) {
            p += 40;
            i = st.indexOf(pat, i + 1);
          }
        }
      }
      for (let y = 0; y < s - 1; y++) for (let x = 0; x < s - 1; x++) {
        const c = m[y][x];
        if (c === m[y][x + 1] && c === m[y + 1][x] && c === m[y + 1][x + 1]) p += 3;
      }
      let dark = 0;
      for (const r of m) for (const v of r) if (v) dark++;
      const total = s * s, k = Math.floor((Math.abs(dark * 20 - total * 10) + total - 1) / total) - 1;
      return p + Math.max(0, k) * 10;
    }
  };
  function encode(data, minVer = 1) {
    if (typeof data === "string") data = new TextEncoder().encode(data);
    let v = Math.max(1, minVer);
    while (v <= 40 && capacity2(v) < data.length) v++;
    if (v > 40) throw new Error(`Zu viele Daten für einen QR-Code (${data.length} Byte, höchstens ${capacity2(40)}).`);
    const cw = codewords(data, v);
    let best = null;
    for (let k = 0; k < 8; k++) {
      const q = new Q2(v);
      q.functions();
      q.place(cw);
      q.mask(k);
      q.formatBits(k);
      const pen = q.penalty();
      if (!best || pen < best[0]) best = [pen, q];
    }
    return best[1].m;
  }
  function toCanvas(m, scale = 6, border = 4) {
    const n = m.length + 2 * border, c = document.createElement("canvas");
    c.width = c.height = n * scale;
    const g = c.getContext("2d");
    g.fillStyle = "#fff";
    g.fillRect(0, 0, c.width, c.height);
    g.fillStyle = "#000";
    m.forEach((row, y) => row.forEach((v, x) => {
      if (v) g.fillRect((x + border) * scale, (y + border) * scale, scale, scale);
    }));
    return c;
  }

  // src/qrui.js
  var MIN = [[5, "5 Minuten"], [15, "15 Minuten"], [60, "1 Stunde"]];
  function qrShow(ctx, kr) {
    const { h: h2, T: T2, engine } = ctx;
    const min = h2("select", {}, MIN.map(([v, l]) => h2("option", { value: v, selected: v === 15 }, l)));
    const withCode = h2("input", { type: "checkbox", checked: true });
    const pic = h2("div", { class: "trpf-qr", style: "text-align:center;margin:8px 0" }), info = h2("div", { class: "trpf-qrinfo", style: "text-align:center;font:14px monospace;margin:4px 0" });
    let timer = 0, exp = 0, code = "";
    const tick = () => {
      const left = Math.floor(exp - Date.now() / 1e3);
      if (left <= 0) {
        pic.replaceChildren();
        info.textContent = T2("Abgelaufen – bei Bedarf einen neuen QR zeigen.");
        clearInterval(timer);
        return;
      }
      info.textContent = (code ? T2("Code: ") + code + "   " : "") + T2("noch {0}:{1}").replace("{0}", Math.floor(left / 60)).replace("{1}", String(left % 60).padStart(2, "0"));
    };
    const make2 = async () => {
      try {
        code = withCode.checked ? newCode() : "";
        const r = await engine.call("qrMake", kr, +min.value, code);
        const c = toCanvas(encode(r.text), 5, 4);
        c.style.cssText = "max-width:100%;image-rendering:pixelated;background:#fff";
        c.dataset.qr = r.text;
        pic.replaceChildren(c);
        exp = r.exp;
        clearInterval(timer);
        timer = setInterval(() => {
          if (!pic.isConnected) return clearInterval(timer);
          tick();
        }, 1e3);
        tick();
      } catch (e) {
        ctx.onError ? ctx.onError(e) : info.textContent = e.message;
      }
    };
    return h2(
      "div",
      {},
      h2("div", { class: "trpf-note note" }, "Zeigt den Schlüsselbund als QR-Code. Das andere Gerät scannt ihn mit der Kamera (öffnet Tropfen Web) oder fügt den Link in Tropfen ein. Jedes Gerät nimmt ihn nur einmal an; nach Ablauf ist er ungültig."),
      h2("label", {}, "Gültig:", min),
      h2("label", {}, withCode, " zusätzlich mit Code schützen (Code mündlich sagen)"),
      h2("button", { class: "pri", onclick: make2 }, "QR zeigen"),
      pic,
      info
    );
  }
  async function qrTake(ctx, text, codeEl, name = "") {
    const head = await ctx.engine.call("qrPeek", text);
    if (head.needsCode && !(codeEl && codeEl.value.trim())) {
      if (codeEl) {
        codeEl.style.display = "";
        codeEl.focus();
      }
      return { needCode: true };
    }
    const r = await ctx.engine.call("qrOpen", text, codeEl ? codeEl.value : "", ctx.used, name);
    if (!r.k.name) r.k.name = name || "Einmal-QR";
    const k = await ctx.addKeyring(r.k);
    ctx.used.push(r.id);
    while (ctx.used.length > 500) ctx.used.shift();
    await ctx.saveUsed(ctx.used);
    return { ok: true, k };
  }

  // src/erweiterungen.js
  var FORMAT2 = "tropfen-erweiterung";
  var VERSION2 = 1;
  var MAX_RULES = 50;
  var MAX_PAT = 200;
  var MAX_REP = 4e3;
  var MAX_TEXT2 = 2e5;
  var ErweiterungError = class extends Error {
  };
  function rules(lst, where) {
    const out = [];
    if (lst == null) return out;
    if (!Array.isArray(lst) || lst.length > MAX_RULES) throw new ErweiterungError(`„${where}“: höchstens ${MAX_RULES} Regeln.`);
    for (const r of lst) {
      if (!r || typeof r !== "object" || typeof r.suche !== "string" || typeof (r.ersetze ?? "") !== "string") throw new ErweiterungError(`„${where}“: jede Regel braucht „suche“ und „ersetze“ (Text).`);
      if (!r.suche || r.suche.length > MAX_PAT || (r.ersetze || "").length > MAX_REP) throw new ErweiterungError(`„${where}“: Muster zu lang oder leer.`);
      if (/\(\?[P<=!#]|\(\?[aiLmsux]/.test(r.suche)) throw new ErweiterungError(`„${where}“: diese Schreibweise gibt es nicht in beiden Sprachen – bitte einfache Muster.`);
      let rx;
      try {
        rx = new RegExp(r.suche, "g" + (r.gross_klein_egal ? "i" : ""));
      } catch (e) {
        throw new ErweiterungError(`„${where}“: Muster ungültig (${e.message}).`);
      }
      out.push([rx, r.ersetze || ""]);
    }
    return out;
  }
  function parse(obj) {
    if (typeof obj === "string") {
      try {
        obj = JSON.parse(obj);
      } catch {
        throw new ErweiterungError("Erweiterung ist kein gültiges JSON.");
      }
    }
    if (!obj || typeof obj !== "object" || obj.format !== FORMAT2) throw new ErweiterungError("Das ist keine Tropfen-Erweiterung.");
    if (obj.v !== VERSION2) throw new ErweiterungError("Diese Erweiterung braucht eine neuere Tropfen-Version.");
    if (typeof obj.id !== "string" || !/^[a-z0-9][a-z0-9_-]{0,39}$/.test(obj.id)) throw new ErweiterungError("„id“ fehlt oder ist ungültig (a–z, 0–9, - und _).");
    const tb = obj.textbausteine || {};
    if (typeof tb !== "object" || Array.isArray(tb) || Object.keys(tb).length > 200 || !Object.entries(tb).every(([k, v]) => /^[A-Za-z0-9_-]{1,30}$/.test(k) && typeof v === "string" && v.length <= MAX_REP))
      throw new ErweiterungError("„textbausteine“: Kürzel (Buchstaben/Ziffern) -> Text.");
    const sp = obj.sprache;
    if (sp != null && !(sp && sp.format === "tropfen-sprache" && sp.texte && typeof sp.texte === "object")) throw new ErweiterungError("„sprache“ ist keine Tropfen-Sprachdatei.");
    return {
      id: obj.id,
      name: String(obj.name || obj.id).slice(0, 60),
      version: String(obj.version || "").slice(0, 20),
      beschreibung: String(obj.beschreibung || "").slice(0, 300),
      textbausteine: { ...tb },
      vor: rules(obj.vor_verschluesseln, "vor_verschluesseln"),
      nach: rules(obj.nach_entschluesseln, "nach_entschluesseln"),
      sprache: sp || null,
      raw: obj
    };
  }
  var fill = (tpl, m) => tpl.replace(/\\(\d)/g, (_, d) => +d < m.length ? m[+d] ?? "" : "");
  function apply(rs, text) {
    if (typeof text !== "string" || text.length > MAX_TEXT2) return text;
    for (const [rx, rep] of rs) {
      rx.lastIndex = 0;
      text = text.replace(rx, (...m) => fill(rep, m.slice(0, -2).filter((x, i) => i === 0 || typeof x !== "object")));
    }
    return text;
  }
  function expandSnippets(exts, text) {
    const tb = {};
    for (const e of exts) Object.assign(tb, e.textbausteine);
    if (!Object.keys(tb).length || typeof text !== "string") return text;
    return text.replace(/(?<![A-Za-z0-9_:]):([A-Za-z0-9_-]{1,30})(?![A-Za-z0-9_-])/g, (m, k) => Object.prototype.hasOwnProperty.call(tb, k) ? tb[k] : m);
  }
  function beforeEncrypt(exts, text) {
    text = expandSnippets(exts, text);
    for (const e of exts) text = apply(e.vor, text);
    return text;
  }
  function afterDecrypt(exts, text) {
    for (const e of exts) text = apply(e.nach, text);
    return text;
  }

  // src/plugin.js
  var STD = {
    id: "std",
    name: "Standard (öffentlich)",
    s1_master: "A1B2C3D4",
    s2_master: "DULLUNGEN",
    s3_master: "DACHADUS",
    s3_zusatzschluessel: "ÖLLERS55",
    kalender: null,
    fingerabdruck: ""
  };
  var DEF_SETTINGS = { stage: 3, limit: "auto", auto: true, tryAll: true, hide: true, rim: true, badge: true, index: true, lang: "auto" };
  var PLAIN_WARN = { kind: "err", err: "⚠ diese Nachricht ging UNVERSCHLÜSSELT raus (Discord-Update? Tropfen konnte das Senden nicht abfangen)" };
  var GEN2 = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789";
  var CSS = `
.trpf-rim{box-shadow:0 0 0 2px var(--trpf-rim,#3ba55d)!important;border-radius:8px;position:relative}
.trpf-rim1{--trpf-rim:#faa61a}.trpf-rim2{--trpf-rim:#5865f2}.trpf-rim3{--trpf-rim:#3ba55d}
.trpf-rim::after{content:attr(data-trpf-rim);position:absolute;right:8px;top:-9px;font-size:10px;line-height:14px;padding:0 6px;border-radius:7px;
 background:var(--trpf-rim,#3ba55d);color:#fff;pointer-events:none;z-index:2}
.trpf-meta.trpf-s1{color:#faa61a}.trpf-meta.trpf-s2{color:#7983f5}.trpf-meta.trpf-s3{color:#3ba55d}
.trpf-btn{display:flex;align-items:center;justify-content:center;gap:2px;height:32px;min-width:32px;padding:0 6px;margin:0 2px;border:0;border-radius:6px;
 background:none;color:var(--interactive-normal,#b5bac1);cursor:pointer;font-size:16px;line-height:1;align-self:center}
.trpf-btn:hover{color:var(--interactive-hover,#fff);background:var(--background-modifier-hover,rgba(255,255,255,.06))}
.trpf-btn.on{color:var(--status-positive,#23a55a)}
.trpf-btn small{font-size:10px;font-weight:700}
.trpf-float{position:fixed;right:24px;bottom:84px;z-index:9999;background:var(--background-floating,#111214);box-shadow:0 2px 10px rgba(0,0,0,.4)}
.trpf-box{margin:4px 0 2px;padding:6px 10px;border-radius:6px;border-left:3px solid var(--status-positive,#23a55a);
 background:var(--background-secondary,rgba(0,0,0,.15));color:var(--text-normal,#dbdee1);font-size:15px;line-height:1.35;white-space:pre-wrap;word-break:break-word;user-select:text}
.trpf-box.wait{border-left-color:var(--text-muted,#949ba4);color:var(--text-muted,#949ba4);font-style:italic}
.trpf-box.err{border-left-color:var(--status-danger,#f23f43);color:var(--text-muted,#949ba4)}
.trpf-meta{display:block;font-size:11px;color:var(--text-muted,#949ba4);margin-bottom:2px;font-style:normal}
.trpf-box button,.trpf-panel button{font:inherit;font-size:13px;padding:3px 10px;margin:4px 6px 0 0;border:0;border-radius:4px;cursor:pointer;
 background:var(--button-secondary-background,#4e5058);color:var(--white-500,#fff)}
.trpf-panel button.pri{background:var(--brand-experiment,var(--brand-500,#5865f2))}
.trpf-panel button.bad{background:var(--status-danger,#da373c)}
.trpf-box img,.trpf-box video{display:block;max-width:400px;max-height:300px;margin-top:6px;border-radius:4px}
[data-trpf-hide] {max-height:1.3em;overflow:hidden;opacity:.45;font-size:11px!important;word-break:break-all}
.trpf-bg{position:fixed;inset:0;z-index:10000;background:rgba(0,0,0,.7);display:flex;align-items:center;justify-content:center}
.trpf-panel{width:min(620px,94vw);max-height:88vh;overflow:auto;padding:16px 20px;border-radius:8px;background:var(--modal-background,var(--background-primary,#313338));
 color:var(--text-normal,#dbdee1);font-size:14px;box-shadow:0 8px 32px rgba(0,0,0,.5)}
.trpf-panel h2{margin:0 0 8px;font-size:20px;color:var(--header-primary,#f2f3f5)}
.trpf-panel h3{margin:16px 0 6px;font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--header-secondary,#b5bac1)}
.trpf-panel input[type=text],.trpf-panel textarea,.trpf-panel select{box-sizing:border-box;width:100%;padding:6px 8px;margin:2px 0 6px;border:0;border-radius:4px;
 background:var(--input-background,var(--background-tertiary,#1e1f22));color:var(--text-normal,#dbdee1);font:inherit}
.trpf-panel textarea{min-height:70px;font-family:monospace;font-size:12px}
.trpf-panel label{display:block;margin:4px 0}
.trpf-row{display:flex;align-items:center;gap:8px;padding:6px 0;border-bottom:1px solid var(--background-modifier-accent,rgba(255,255,255,.06))}
.trpf-row .n{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.trpf-row .fp{font-family:monospace;font-size:12px;color:var(--text-muted,#949ba4)}
.trpf-note{font-size:12px;color:var(--text-muted,#949ba4);margin:6px 0}
.trpf-hits{max-height:50vh;overflow:auto;margin:6px 0}.trpf-hit{padding:6px 8px;border-radius:6px;cursor:pointer;white-space:pre-wrap;word-break:break-word}.trpf-hit:hover,.trpf-hit:focus{background:var(--background-modifier-hover,rgba(255,255,255,.06));outline:none}.trpf-hit-h{font-size:11px;color:var(--text-muted,#949ba4)}.trpf-hit mark{background:#faa61a;color:#000;border-radius:2px}
.trpf-warn{font-size:12px;color:var(--text-warning,#f0b232);margin:6px 0}
.trpf-toast{position:fixed;left:50%;bottom:90px;transform:translateX(-50%);z-index:10001;padding:8px 14px;border-radius:6px;max-width:80vw;
 background:var(--background-floating,#111214);color:var(--text-normal,#dbdee1);box-shadow:0 4px 16px rgba(0,0,0,.4);font-size:14px}
.trpf-toast.err{border-left:3px solid var(--status-danger,#f23f43)}
`;
  var T = (s) => s;
  var TR_PROPS = /* @__PURE__ */ new Set(["title", "placeholder", "aria-label"]);
  function h(tag2, props, ...kids) {
    const e = document.createElement(tag2);
    for (let [k, v] of Object.entries(props || {})) {
      if (v == null || v === false) continue;
      if (TR_PROPS.has(k) && typeof v === "string") v = T(v);
      if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
      else if (k === "class") e.className = v;
      else if (k === "style") e.style.cssText = v;
      else if (k in e && k !== "list") e[k] = v;
      else e.setAttribute(k, v);
    }
    for (const c of kids.flat()) if (c != null && c !== false) e.append(c instanceof Node ? c : typeof c === "string" ? T(c) : String(c));
    return e;
  }
  function dragOut(el, name, type, data) {
    el.draggable = true;
    el.title = "Klicken zum Speichern – oder auf den Desktop/in einen Ordner ziehen";
    el.addEventListener("dragstart", (e) => {
      const url = URL.createObjectURL(new Blob([data], { type: type || "application/octet-stream" }));
      e.dataTransfer.setData("DownloadURL", `${type || "application/octet-stream"}:${name.replace(/:/g, "_")}:${url}`);
      e.dataTransfer.effectAllowed = "copy";
      setTimeout(() => URL.revokeObjectURL(url), 12e4);
    });
    return el;
  }
  var genSecret = (groups) => Array.from({ length: groups }, () => Array.from(crypto.getRandomValues(new Uint32Array(5)), (x) => GEN2[x % GEN2.length]).join("")).join("-");
  var fold = (s) => (s || "").normalize("NFKC").toLocaleLowerCase();
  function createTropfen(host) {
    const engine = new Engine();
    let keyrings = [], channels = {}, settings = { ...DEF_SETTINGS }, syncCfg = {}, syncTimer = 0, syncBusy = false;
    const cache = /* @__PURE__ */ new Map(), queue = [], unpatch = [], own = /* @__PURE__ */ new Map();
    let observer = null, styleEl = null, scanTimer = 0, running = false, alive = false, toastEl = null, toastT = 0, sendOk = false;
    const sendingOwn = /* @__PURE__ */ new WeakSet();
    const idx = /* @__PURE__ */ new Map(), idxDirty = /* @__PURE__ */ new Set();
    let idxBoxes = {}, idxReady = null, idxTimer = 0;
    async function loadAll() {
      keyrings = await host.load("keyrings") || [];
      channels = await host.load("channels") || {};
      settings = { ...DEF_SETTINGS, ...await host.load("settings") || {} };
      syncCfg = await host.load("sync") || {};
      customLangs = await host.load("sprachen") || {};
      qrUsed = await host.load("qr_benutzt") || [];
      loadExts(await host.load("erweiterungen") || []);
      applyLang();
    }
    let customLangs = {}, qrUsed = [], exts = [], extRaw = [];
    function loadExts(list) {
      exts = [];
      extRaw = [];
      for (const o of list) {
        try {
          exts.push(parse(o));
          extRaw.push(o);
        } catch (e) {
          console.warn("[Tropfen] Erweiterung:", e.message);
        }
      }
      for (const e of exts) if (e.sprache) customLangs[String(e.sprache.sprache || e.id).toLowerCase().slice(0, 12)] = e.sprache;
    }
    function applyLang() {
      let loc = "";
      try {
        loc = host.locale && host.locale() || document.documentElement.lang || navigator.language;
      } catch {
      }
      T = pick(settings.lang || "auto", loc, customLangs);
    }
    const saveSync = () => host.save("sync", syncCfg);
    function limitNow() {
      if (settings.limit !== "auto") return Math.max(500, +settings.limit || 2e3);
      try {
        const u = host.userStore()?.getCurrentUser?.();
        return u && u.premiumType > 0 ? 4e3 : 2e3;
      } catch {
        return 2e3;
      }
    }
    const saveKeyrings = () => host.save("keyrings", keyrings);
    const saveChannels = () => host.save("channels", channels);
    const saveSettings = () => host.save("settings", settings);
    const allKeyrings = () => [STD, ...keyrings];
    const krById = (id) => allKeyrings().find((k) => k.id === id) || null;
    const chan = (cid) => channels[cid] || {};
    const chanKr = (cid) => krById(chan(cid).kr) || null;
    const isOn = (cid) => !!chan(cid).on;
    function setChan(cid, patch) {
      if (patch.on && !chan(cid).on) patch.since = Date.now();
      channels[cid] = { ...chan(cid), ...patch };
      saveChannels();
      refreshButtons();
    }
    const curCid = () => {
      try {
        return host.selectedChannelId() || urlCid();
      } catch {
        return urlCid();
      }
    };
    const urlCid = () => (location.pathname.match(/\/channels\/[^/]+\/(\d+)/) || [])[1] || null;
    const chanName = (cid) => {
      try {
        const c = host.channelStore()?.getChannel?.(cid);
        return c ? c.name ? "#" + c.name : (c.rawRecipients || []).map((r) => r.global_name || r.username).join(", ") || "Direktnachricht" : "Kanal";
      } catch {
        return "Kanal";
      }
    };
    function toast(text, err = false, ms = 3500) {
      if (toastEl) toastEl.remove();
      toastEl = h("div", { class: "trpf-toast" + (err ? " err" : "") }, String(text));
      document.body.append(toastEl);
      clearTimeout(toastT);
      toastT = setTimeout(() => {
        toastEl && toastEl.remove();
        toastEl = null;
      }, ms);
    }
    function download(bytes, name, type = "application/octet-stream") {
      const url = URL.createObjectURL(new Blob([bytes], { type }));
      const a = h("a", { href: url, download: name, style: "display:none" });
      document.body.append(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 6e4);
    }
    function pickFiles(accept, multiple = false) {
      return new Promise((res) => {
        const i = h("input", { type: "file", accept, multiple, style: "display:none", onchange: () => {
          res([...i.files]);
          i.remove();
        }, oncancel: () => {
          res([]);
          i.remove();
        } });
        document.body.append(i);
        i.click();
      });
    }
    function stageFor() {
      return [1, 2, 3].includes(+settings.stage) ? +settings.stage : 3;
    }
    function needKr(cid) {
      const kr = chanKr(cid) || STD;
      return kr;
    }
    function failSend(text, e) {
      const bg = modal(h(
        "div",
        {},
        h("h2", {}, "Tropfen: nicht gesendet"),
        h("div", { class: "trpf-warn" }, "Die Nachricht wurde NICHT gesendet (auch nicht unverschlüsselt): " + (e && e.message || e)),
        h("div", { class: "trpf-note" }, "Dein Text:"),
        h("textarea", { readOnly: true, value: text }),
        h("button", { class: "pri", onclick: () => {
          navigator.clipboard?.writeText(text);
          toast("Kopiert.");
        } }, "Kopieren"),
        h("button", { onclick: () => bg.close() }, "Schließen")
      ));
    }
    function patchSending() {
      const MA = host.messageActions();
      if (!MA || typeof MA.sendMessage !== "function") {
        console.warn("[Tropfen] sendMessage nicht gefunden");
        return false;
      }
      unpatch.push(host.patch(MA, "sendMessage", (orig, args) => {
        const [cid, msg, ...rest] = args;
        if (!cid || !isOn(cid) || !msg || typeof msg.content !== "string" || !msg.content.trim() || sendingOwn.has(msg) || looksLikeQ32(msg.content))
          return orig(...args);
        const text = msg.content, st = stageFor(), kr = needKr(cid);
        return (async () => {
          toast(`🔒 Tropfen verschlüsselt (S${st}${st === 3 ? ", ein paar Sekunden" : ""}) …`, false, 15e3);
          let parts;
          try {
            parts = await engine.call("encodeParts", beforeEncrypt(exts, text), kr, st, limitNow());
          } catch (e) {
            toastEl && toastEl.remove();
            failSend(text, e);
            return void 0;
          }
          toastEl && toastEl.remove();
          let res;
          for (const p of parts) own.set(p.code, { kind: "ok", plain: p.plain, stage: st, kr: kr.name, kid: kr.id });
          if (own.size > 200) own.delete(own.keys().next().value);
          for (let i = 0; i < parts.length; i++) {
            const m = { ...msg, content: parts[i].code };
            sendingOwn.add(m);
            res = await orig(cid, m, ...i === 0 ? rest : rest.map((o) => o && typeof o === "object" ? { ...o, messageReference: void 0 } : o));
          }
          if (parts.length > 1) toast(`🔒 Lange Nachricht: in ${parts.length} Teilen gesendet.`);
          return res;
        })();
      }));
      if (typeof MA.editMessage === "function") unpatch.push(host.patch(MA, "editMessage", (orig, args) => {
        const [cid, mid, body, ...rest] = args;
        if (!cid || !isOn(cid) || !body || typeof body.content !== "string" || !body.content.trim() || looksLikeQ32(body.content)) return orig(...args);
        const text = body.content;
        return (async () => {
          let parts;
          try {
            parts = await engine.call("encodeParts", beforeEncrypt(exts, text), needKr(cid), stageFor(), limitNow());
          } catch (e) {
            failSend(text, e);
            return void 0;
          }
          if (parts.length > 1) {
            failSend(text, "Zu lang für eine bearbeitete Nachricht (Teile nur beim Senden).");
            return void 0;
          }
          own.set(parts[0].code, { kind: "ok", plain: parts[0].plain, stage: stageFor(), kr: needKr(cid).name, kid: needKr(cid).id });
          return orig(cid, mid, { ...body, content: parts[0].code }, ...rest);
        })();
      }));
      const UA = host.uploadActions && host.uploadActions();
      if (UA && typeof UA.uploadFiles === "function") unpatch.push(host.patch(UA, "uploadFiles", (orig, args) => {
        const o = args[0];
        const pm = o && o.parsedMessage;
        if (!o || !isOn(o.channelId) || !pm || typeof pm.content !== "string" || !pm.content.trim() || looksLikeQ32(pm.content)) return orig(...args);
        const text = pm.content;
        return (async () => {
          let parts;
          try {
            parts = await engine.call("encodeParts", beforeEncrypt(exts, text), needKr(o.channelId), stageFor(), limitNow());
            if (parts.length > 1) throw new Error("Bildunterschrift zu lang");
          } catch (e) {
            failSend(text, e);
            return void 0;
          }
          own.set(parts[0].code, { kind: "ok", plain: parts[0].plain, stage: stageFor(), kr: needKr(o.channelId).name, kid: needKr(o.channelId).id });
          return orig({ ...o, parsedMessage: { ...pm, content: parts[0].code } }, ...args.slice(1));
        })();
      }));
      return true;
    }
    function tryOrder(cid, stage) {
      const first = chanKr(cid);
      const rest = settings.tryAll || !first ? allKeyrings().filter((k) => k !== first) : [];
      const list = first ? [first, ...rest] : rest;
      return stage === 3 ? list.slice(0, 8) : list;
    }
    async function decryptText(cid, content, stage, allowS1) {
      let last = null;
      const order = allowS1 && !stage ? [chanKr(cid) || STD] : tryOrder(cid, stage);
      for (const kr of order) {
        try {
          const r = await engine.call("decode", content, kr, allowS1);
          if (!chan(cid).kr && kr.id !== "std") {
            setChan(cid, { kr: kr.id });
            toast(`🔑 ${chanName(cid)} nutzt jetzt den Schlüsselbund „${kr.name}“.`);
          }
          return { ...r, kr: kr.name, kid: kr.id };
        } catch (e) {
          last = e;
          if (e.kind !== "auth") break;
        }
      }
      throw last || new Error("kein Schlüsselbund");
    }
    function msgInfo(li) {
      const m = li.id.match(/^chat-messages-(\d+)-(\d+)$/);
      if (!m) return null;
      const [, cid, mid] = m;
      let msg = null;
      try {
        msg = host.messageStore()?.getMessage?.(cid, mid) || null;
      } catch {
      }
      const contentEl = li.querySelector(`[id="message-content-${mid}"]`);
      let content = msg ? msg.content : null;
      if (content == null && contentEl) {
        const c = contentEl.cloneNode(true);
        c.querySelectorAll("time,[class*='timestamp']").forEach((x) => x.remove());
        content = c.textContent;
      }
      const atts = (msg && msg.attachments || []).filter((a) => /\.trpf$/i.test(a.filename || "") || /\.png$/i.test(a.filename || "") && isOn(cid)).map((a) => /\.png$/i.test(a.filename || "") ? { ...a, stego: true } : a);
      let plainOwn = false, mine = false;
      try {
        const me = host.currentUserId && host.currentUserId(), c = chan(cid), ts = msg && msg.timestamp ? +new Date(msg.timestamp) : 0;
        mine = !!(me && msg && msg.author && msg.author.id === me);
        plainOwn = !!(mine && c.on && c.since && ts > c.since + 1e3 && (msg.content || "").trim() && !looksLikeQ32(msg.content) && !own.has(msg.content));
      } catch {
      }
      const accEl = li.querySelector(`[id="message-accessories-${mid}"]`);
      return { cid, mid, li, content: content || "", contentEl, accEl, atts, plainOwn, mine, ts: msg && msg.timestamp ? +new Date(msg.timestamp) : 0, author: msg && msg.author && msg.author.id };
    }
    function boxFor(info) {
      let box = info.li.querySelector(`.trpf-box[data-mid="${info.mid}"]`);
      if (box) return box;
      box = h("div", { class: "trpf-box", "data-mid": info.mid });
      if (info.contentEl && info.contentEl.parentElement) info.contentEl.after(box);
      else if (info.accEl && info.accEl.parentElement) info.accEl.before(box);
      else return null;
      return box;
    }
    function render(info, st) {
      const box = boxFor(info);
      if (!box) return;
      const key3 = JSON.stringify([st.kind, st.plain, st.err, st.kr, st.stage, st.text, info.atts.length]);
      if (box.dataset.key === key3) return;
      box.dataset.key = key3;
      box.textContent = "";
      box.className = "trpf-box" + (st.kind === "wait" ? " wait" : st.kind === "err" ? " err" : "");
      if (st.kind === "wait") box.append(h("span", { class: "trpf-meta" }, `🔒 Tropfen S${st.stage || "?"} – entschlüssele …`));
      else if (st.kind === "ok") {
        if (settings.badge !== false) box.append(h("span", { class: "trpf-meta trpf-s" + st.stage }, `🔓 Tropfen S${st.stage} · ${st.kr}`));
        box.append(afterDecrypt(exts, st.plain));
      } else if (st.kind === "err") {
        box.append(h("span", { class: "trpf-meta" }, `🔒 Tropfen${st.stage ? " S" + st.stage : ""} – ${st.err}`));
        box.append(
          h("button", { onclick: () => openPanel(info.cid) }, "Schlüsselbund wählen …"),
          h("button", { onclick: () => {
            cache.delete(ckey(info));
            scanSoon();
          } }, "Nochmal")
        );
      } else if (st.kind === "click") {
        box.append(
          h("span", { class: "trpf-meta" }, `🔒 Tropfen S${st.stage}`),
          h("button", { onclick: () => {
            cache.set(ckey(info), { kind: "wait", stage: st.stage });
            queue.unshift(info);
            pump();
            scanSoon();
          } }, "Entschlüsseln")
        );
      }
      for (const a of info.atts) box.append(fileButton(info, a));
      if (info.contentEl) {
        if (settings.hide && st.kind === "ok") info.contentEl.setAttribute("data-trpf-hide", "");
        else info.contentEl.removeAttribute("data-trpf-hide");
      }
    }
    function fileButton(info, a) {
      const wrap = h("div", {});
      const btn = h("button", { onclick: async () => {
        btn.disabled = true;
        btn.textContent = T(`📎 ${a.filename}: lade …`);
        try {
          let data = await host.fetchBytes(a.url);
          if (a.stego) {
            const hidden = extract(data);
            if (!hidden) {
              btn.textContent = T(`🖼 ${a.filename}: kein Versteck`);
              return;
            }
            data = hidden;
          }
          btn.textContent = T(`📎 ${a.filename}: entschlüssele …`);
          let out = null, last = null;
          for (const kr of tryOrder(info.cid, 3)) {
            try {
              out = await engine.call("decryptFile", data, kr);
              out.kr = kr.name;
              break;
            } catch (e) {
              last = e;
              if (e.kind !== "auth") break;
            }
          }
          if (!out) throw last || new Error("kein Schlüsselbund passt");
          const type = mimeOf(out.name);
          btn.textContent = T(`💾 ${out.name} speichern`);
          btn.disabled = false;
          btn.onclick = () => download(out.data, out.name, type);
          dragOut(btn, out.name, type, out.data);
          wrap.append(h("span", { class: "trpf-meta" }, `🔓 S${out.stage} · ${out.kr} · ${out.name} (${fmtSize(out.size)})`));
          const url = URL.createObjectURL(new Blob([out.data], { type }));
          if (type.startsWith("image/")) wrap.append(h("img", { src: url }));
          else if (type.startsWith("video/")) wrap.append(h("video", { src: url, controls: true }));
          else if (type.startsWith("audio/")) wrap.append(h("audio", { src: url, controls: true }));
          else if (type.startsWith("text/") && out.size < 2e5) wrap.append(h("div", { style: "margin-top:6px;font-family:monospace;font-size:12px;max-height:240px;overflow:auto" }, new TextDecoder().decode(out.data)));
        } catch (e) {
          btn.disabled = false;
          btn.textContent = T(`📎 ${a.filename}: ${T(e.message)} – nochmal`);
        }
      } }, a.stego ? `🔍 ${a.filename}: Versteck prüfen` : `🔓 ${a.filename} entschlüsseln`);
      wrap.prepend(btn);
      return wrap;
    }
    const ckey = (info) => info.mid + ":" + info.content.length + ":" + info.content.slice(0, 40) + info.content.slice(-40);
    const stats = { scans: 0 };
    function scan() {
      scanTimer = 0;
      stats.scans++;
      if (!alive) return;
      injectButtons();
      const lis = document.querySelectorAll('li[id^="chat-messages-"]');
      for (const li of lis) {
        const info = msgInfo(li);
        if (!info) continue;
        const k = ckey(info);
        let st = cache.get(k);
        if (st === void 0 && own.has(info.content)) {
          st = own.get(info.content);
          cache.set(k, st);
          if (st && st.kind === "ok") idxAdd(info.cid, info.mid, st.plain, st.kid);
        }
        if (st === void 0) {
          const stage = guessStage(info.content);
          const letters = (info.content.match(/[A-Za-z]/g) || []).length;
          const s1 = !stage && isOn(info.cid) && (letters >= 8 || info.mine && letters >= 1);
          if (!stage && !s1 && info.plainOwn) {
            st = PLAIN_WARN;
            cache.set(k, st);
            render(info, st);
            continue;
          }
          if (!stage && !s1 && !info.atts.length) {
            cache.set(k, null);
            continue;
          }
          if (!stage && !s1) st = { kind: "files" };
          else if (settings.auto && (stage !== 3 || engine.mode === "worker")) {
            st = { kind: "wait", stage, s1 };
            queue.push(info);
          } else st = { kind: "click", stage };
          cache.set(k, st);
          if (cache.size > 2e3) cache.delete(cache.keys().next().value);
        }
        if (st) render(info, st);
      }
      pump();
    }
    async function pump() {
      if (running) return;
      running = true;
      try {
        while (alive && queue.length) {
          const info = queue.shift(), k = ckey(info), st = cache.get(k);
          if (!st || st.kind !== "wait") continue;
          if (!document.getElementById(`chat-messages-${info.cid}-${info.mid}`)) {
            cache.delete(k);
            continue;
          }
          let res;
          try {
            const r = await decryptText(info.cid, info.content, st.stage, !!st.s1);
            res = { kind: "ok", plain: r.plain, stage: r.stage, kr: r.kr, kid: r.kid };
            idxAdd(info.cid, info.mid, r.plain, r.kid);
          } catch (e) {
            res = st.s1 ? info.plainOwn ? PLAIN_WARN : null : { kind: "err", stage: st.stage, err: e.kind === "auth" ? "kein passender Schlüsselbund" : e.message };
          }
          cache.set(k, res);
          const li = document.getElementById(`chat-messages-${info.cid}-${info.mid}`);
          if (li) {
            const ni = msgInfo(li);
            if (ni && res) render(ni, res);
            else if (ni && !res && ni.atts.length) render(ni, { kind: "files" });
            else if (ni && !res) removeBox(ni);
          }
        }
      } finally {
        running = false;
      }
    }
    function removeBox(info) {
      info.li.querySelector(`.trpf-box[data-mid="${info.mid}"]`)?.remove();
    }
    const scanSoon = () => {
      if (!scanTimer) scanTimer = setTimeout(scan, 120);
    };
    function idxLoad() {
      if (!idxReady) idxReady = (async () => {
        idxBoxes = await host.load("suche") || {};
        for (const [kid, box] of Object.entries(idxBoxes)) {
          const kr = krById(kid);
          const ents = kr ? await engine.call("idxOpen", kr, box).catch(() => null) : null;
          if (!ents) {
            delete idxBoxes[kid];
            continue;
          }
          for (const [cid, mid, t, text] of ents) idx.set(cid + ":" + mid, { cid, mid, t, text, kid });
        }
      })().catch((e) => {
        console.warn("[Tropfen] Such-Index:", e);
      });
      return idxReady;
    }
    async function idxAdd(cid, mid, text, kid) {
      if (!settings.index || !text || !kid) return;
      await idxLoad();
      const key3 = cid + ":" + mid, old = idx.get(key3);
      text = String(text).slice(0, MAX_TEXT);
      if (old && old.text === text && old.kid === kid) return;
      if (old && old.kid !== kid) idxDirty.add(old.kid);
      idx.set(key3, { cid, mid, t: snowflakeTime(mid), text, kid });
      if (idx.size > MAX_ENTRIES) {
        const all = [...idx.entries()].sort((a, b) => a[1].t - b[1].t);
        for (const [k2, e] of all.slice(0, idx.size - MAX_ENTRIES)) {
          idx.delete(k2);
          idxDirty.add(e.kid);
        }
      }
      idxDirty.add(kid);
      clearTimeout(idxTimer);
      idxTimer = setTimeout(() => idxSave().catch(() => {
      }), 4e3);
    }
    async function idxSave() {
      clearTimeout(idxTimer);
      idxTimer = 0;
      const kids = [...idxDirty];
      idxDirty.clear();
      for (const kid of kids) {
        const kr = krById(kid);
        const ents = [...idx.values()].filter((e) => e.kid === kid).sort((a, b) => a.t - b.t).map((e) => [e.cid, e.mid, e.t, e.text]);
        if (!kr || !ents.length) {
          delete idxBoxes[kid];
          continue;
        }
        idxBoxes[kid] = await engine.call("idxSeal", kr, ents);
      }
      await host.save("suche", idxBoxes);
    }
    async function idxClear(kid) {
      for (const [k, e] of idx) if (!kid || e.kid === kid) idx.delete(k);
      if (kid) delete idxBoxes[kid];
      else idxBoxes = {};
      await host.save("suche", idxBoxes);
    }
    function jumpTo(e) {
      let gid = "@me";
      try {
        gid = host.channelStore()?.getChannel?.(e.cid)?.guild_id || "@me";
      } catch {
      }
      const path = `/channels/${gid}/${e.cid}/${e.mid}`;
      try {
        if (host.navigate && host.navigate(path) !== false) return true;
      } catch {
      }
      const li = document.getElementById(`chat-messages-${e.cid}-${e.mid}`);
      if (li) {
        li.scrollIntoView({ block: "center" });
        return true;
      }
      try {
        history.pushState({}, "", path);
        dispatchEvent(new PopStateEvent("popstate"));
        return true;
      } catch {
        return false;
      }
    }
    const lockBtn = (extra) => h("button", {
      class: "trpf-btn" + (extra || ""),
      type: "button",
      onclick: (e) => {
        e.preventDefault();
        toggle(curCid());
      },
      oncontextmenu: (e) => {
        e.preventDefault();
        openPanel(curCid());
      }
    });
    const liveBtn = () => h("button", {
      class: "trpf-btn trpf-livebtn",
      type: "button",
      title: "Tropfen Live-Link – Ton über ein virtuelles Kabel (wie die Live-Leiste der App)",
      onclick: (e) => {
        e.preventDefault();
        live.open();
      },
      oncontextmenu: (e) => {
        e.preventDefault();
        openPanel(curCid());
      }
    }, "📡");
    function injectButtons() {
      const cid = curCid();
      let any = false;
      for (const ta of document.querySelectorAll('form [class*="channelTextArea"]')) {
        const bar = ta.querySelector('[class^="buttons"], [class*=" buttons_"]');
        if (!bar) continue;
        any = true;
        if (!bar.querySelector(":scope > .trpf-btn")) bar.prepend(liveBtn(), lockBtn());
      }
      const flo = document.querySelector(".trpf-float");
      if (any) flo && flo.remove();
      else if (!flo && document.querySelector('form [role="textbox"]')) document.body.append(lockBtn(" trpf-float"));
      refreshButtons(cid);
    }
    function refreshButtons(cid = curCid()) {
      for (const b of document.querySelectorAll(".trpf-btn:not(.trpf-livebtn)")) {
        const on2 = cid && isOn(cid), kr = chanKr(cid);
        const state = [on2, stageFor(), kr && kr.id].join("|");
        if (b.dataset.state === state) continue;
        b.dataset.state = state;
        b.classList.toggle("on", !!on2);
        b.title = T(on2 ? `Tropfen AN – S${stageFor()} mit „${(kr || STD).name}“ (Klick: aus · Rechtsklick: Einstellungen)` : "Tropfen AUS – Nachrichten gehen unverschlüsselt raus (Klick: an · Rechtsklick: Einstellungen)");
        b.replaceChildren(on2 ? "🔒" : "🔓", on2 ? h("small", {}, "S" + stageFor()) : "");
      }
      const on = cid && isOn(cid) && settings.rim !== false;
      for (const f of document.querySelectorAll('[class*="channelTextArea"]')) {
        if (f.parentElement && f.parentElement.closest('[class*="channelTextArea"]')) continue;
        f.classList.toggle("trpf-rim", !!on);
        for (const n of [1, 2, 3]) f.classList.toggle("trpf-rim" + n, !!on && stageFor() === n);
        if (on) f.dataset.trpfRim = `🔒 S${stageFor()} · ${(chanKr(cid) || STD).name}`;
        else delete f.dataset.trpfRim;
      }
    }
    function toggle(cid) {
      if (!cid) return toast("Erst einen Kanal öffnen.", true);
      if (!sendOk && !isOn(cid)) return toast("Tropfen kann das Senden in dieser Discord-Version nicht abfangen – Verschlüsseln ist aus Sicherheitsgründen gesperrt. Entschlüsseln geht.", true, 8e3);
      if (isOn(cid)) {
        setChan(cid, { on: false });
        return toast("🔓 Tropfen aus – Nachrichten in diesem Kanal gehen unverschlüsselt raus.");
      }
      if (!chanKr(cid) && keyrings.length) {
        setChan(cid, { on: true });
        openPanel(cid, "Wähle den Schlüsselbund für diesen Kanal.");
        return;
      }
      setChan(cid, { on: true });
      const kr = chanKr(cid) || STD;
      toast(kr === STD ? "🔒 Tropfen an – ACHTUNG: Standard-Schlüssel sind öffentlich. Für echte Geheimhaltung einen eigenen Schlüsselbund anlegen (Rechtsklick)." : `🔒 Tropfen an – S${stageFor()} mit „${kr.name}“.`, kr === STD, 6e3);
    }
    function shield(el) {
      for (const t of ["keydown", "keyup", "keypress", "input", "beforeinput", "paste", "copy", "cut", "focusin", "focusout"])
        el.addEventListener(t, (e) => {
          if (!(t === "keydown" && e.key === "Escape" && el.classList.contains("trpf-bg"))) e.stopPropagation();
        });
      return el;
    }
    function modal(content) {
      const bg = shield(h("div", { class: "trpf-bg", onmousedown: (e) => {
        if (e.target === bg) close();
      } }, h("div", { class: "trpf-panel" }, content)));
      const esc2 = (e) => {
        if (e.key === "Escape" && bg.isConnected && bg === [...document.querySelectorAll(".trpf-bg")].pop()) {
          e.stopPropagation();
          close();
        }
      };
      function close() {
        bg.remove();
        document.removeEventListener("keydown", esc2, true);
      }
      document.addEventListener("keydown", esc2, true);
      document.body.append(bg);
      bg.close = close;
      return bg;
    }
    function openPanel(cid, hint, view) {
      document.querySelectorAll(".trpf-bg").forEach((b) => b.close ? b.close() : b.remove());
      const root = h("div", {});
      const bg = modal(root);
      buildPanel(root, cid, hint, () => bg.close(), view);
      setTimeout(() => root.querySelector("input[type=text],textarea")?.focus(), 30);
    }
    const strip = (k) => ({ name: k.name, s1_master: k.s1_master, s2_master: k.s2_master, s3_master: k.s3_master, s3_zusatzschluessel: k.s3_zusatzschluessel || "", kalender: k.kalender || null });
    const safeFile = (n) => (n || "bund").replace(/[<>:"/\\|?*\x00-\x1f]+/g, "_").slice(0, 60);
    async function addKeyring(k, replaceId) {
      k = { ...strip(k), id: replaceId || "k" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6) };
      k.name = (k.name || "").replace(/[\x00-\x1f\x7f]/g, "").replace(/\s+/g, " ").trim().slice(0, 60);
      if (!k.name) throw new Error("Bitte einen Namen angeben.");
      k.fingerabdruck = await engine.call("fingerprint", k);
      const same = keyrings.find((x) => x.id !== replaceId && fold(x.name) === fold(k.name));
      if (same) {
        k.id = same.id;
        k.name = same.name;
      }
      keyrings = keyrings.filter((x) => x.id !== k.id && x.id !== replaceId).concat(k).sort((a, b) => fold(a.name).localeCompare(fold(b.name)));
      if (replaceId && replaceId !== k.id) {
        for (const c of Object.keys(channels)) if (channels[c].kr === replaceId) channels[c].kr = k.id;
      }
      await saveKeyrings();
      saveChannels();
      cache.clear();
      scanSoon();
      syncSoon();
      return k;
    }
    async function decryptFileBytes(data, cid) {
      let last = null;
      for (const kr of tryOrder(cid, 3)) {
        try {
          const out = await engine.call("decryptFile", data, kr);
          out.kr = kr.name;
          return out;
        } catch (e) {
          last = e;
          if (e.kind !== "auth") break;
        }
      }
      throw last && last.kind === "auth" ? new Error("Kein Schlüsselbund passt zu dieser Datei.") : last || new Error("kein Schlüsselbund");
    }
    function preview(out) {
      const type = mimeOf(out.name), wrap = h("div", {});
      wrap.append(
        h("span", { class: "trpf-meta" }, `🔓 S${out.stage} · ${out.kr} · ${out.name} (${fmtSize(out.size)})`),
        dragOut(h("button", { class: "pri", onclick: () => download(out.data, out.name, type) }, `💾 ${out.name} speichern`), out.name, type, out.data)
      );
      const url = URL.createObjectURL(new Blob([out.data], { type }));
      if (type.startsWith("image/")) wrap.append(h("img", { src: url }));
      else if (type.startsWith("video/")) wrap.append(h("video", { src: url, controls: true }));
      else if (type.startsWith("audio/")) wrap.append(h("audio", { src: url, controls: true }));
      else if (type.startsWith("text/") && out.size < 2e5) wrap.append(h("div", { style: "margin-top:6px;font-family:monospace;font-size:12px;max-height:240px;overflow:auto;white-space:pre-wrap" }, new TextDecoder().decode(out.data)));
      return wrap;
    }
    function krSelect(cid, withAuto) {
      const cur = cid && chan(cid).kr;
      return h(
        "select",
        {},
        withAuto ? h("option", { value: "" }, "– automatisch (der passende wird gemerkt) –") : null,
        allKeyrings().map((k) => h("option", { value: k.id, selected: cur ? cur === k.id : !withAuto && k === (keyrings[0] || STD) }, k.id === "std" ? k.name : `${k.name}  ·  ${k.fingerabdruck}`))
      );
    }
    function showNotice() {
      const root = h("div", {});
      const bg = modal(root);
      root.append(
        h("h2", {}, "Tropfen – bitte einmal lesen"),
        h(
          "ul",
          { style: "margin:0 0 10px 18px;line-height:1.5" },
          h("li", {}, "Client-Mods wie BetterDiscord und Vencord verstoßen gegen die Discord-Nutzungsbedingungen. Gesperrt wird dafür selten – das Risiko trägst du."),
          h("li", {}, "Die Standard-Schlüssel sind öffentlich (nur Tarnung). Für echte Geheimhaltung einen eigenen Schlüsselbund anlegen und nur persönlich/über den Schlüsseltausch weitergeben."),
          h("li", {}, "Die Verschlüsselung ist gegen Testvektoren und die Tropfen-App geprüft, aber nicht von unabhängiger Seite auditiert. Keine Gewähr (MIT-Lizenz)."),
          h("li", {}, "Live-Link über Funkgeräte: Im Amateurfunk ist Verschlüsselung verboten; PMR446/Freenet/CB je nach Land eingeschränkt."),
          h("li", {}, "Weitergabe/Nutzung in anderen Ländern: dort geltende Gesetze zu Verschlüsselung beachten.")
        ),
        h("div", { style: "text-align:right" }, h("button", { class: "pri", onclick: () => {
          settings.notice = 1;
          saveSettings();
          bg.close();
        } }, "Verstanden"))
      );
    }
    const syncReady = () => syncCfg.auto && syncCfg.pw && ["gist", "repo", "server"].includes(syncCfg.art);
    function syncSoon() {
      if (!syncReady()) return;
      clearTimeout(syncTimer);
      syncTimer = setTimeout(() => runSync(true).catch(() => {
      }), 3e3);
    }
    function adoptKeyrings(list, dev) {
      keyrings = list.sort((a, b) => fold(a.name).localeCompare(fold(b.name)));
      const ids = new Set(keyrings.map((k) => k.id));
      for (const c of Object.keys(channels)) if (channels[c].kr && !ids.has(channels[c].kr)) delete channels[c].kr;
      syncCfg.dev = dev;
      saveKeyrings();
      saveChannels();
      cache.clear();
      scanSoon();
    }
    const syncMsg = (st) => `${st.neu} neu, ${st.geaendert} geändert, ${st.geloescht} gelöscht – ${st.eintraege} Schlüsselbunde auf allen Geräten.`;
    async function runSync(silent, pw2 = syncCfg.pw) {
      if (syncBusy) throw new Error("Abgleich läuft schon.");
      if (!host.http) throw new Error("Diese Plugin-Version kann nicht ins Netz – bitte neu installieren.");
      if (!pw2) throw new Error("Bitte das Sync-Passwort eingeben.");
      syncBusy = true;
      try {
        const r = await syncOnce({ http: host.http, engine, cfg: syncCfg, keyrings, dev: syncCfg.dev, pw: pw2 });
        adoptKeyrings(r.keyrings, r.dev);
        if (r.gist_id) syncCfg.gist_id = r.gist_id;
        syncCfg.letzter = (/* @__PURE__ */ new Date()).toLocaleString("de-DE");
        saveSync();
        if (!silent || r.stats.neu + r.stats.geaendert + r.stats.geloescht) toast("⟳ Geräte-Sync: " + syncMsg(r.stats));
        return r;
      } catch (e) {
        if (silent) toast("Geräte-Sync: " + e.message, true, 6e3);
        throw e;
      } finally {
        syncBusy = false;
      }
    }
    function buildPanel(root, cid, hint, close, startView) {
      shield(root);
      let view = startView || { name: "main" };
      const go = (v) => {
        view = v;
        draw();
        setTimeout(() => root.querySelector("input[type=text],textarea")?.focus(), 30);
      };
      const back = () => h("button", { onclick: () => go({ name: "main" }) }, "← Zurück");
      const status = h("div", {});
      const say = (text, bad) => {
        status.className = bad ? "trpf-warn" : "trpf-note";
        status.textContent = T(text);
      };
      function viewMain() {
        root.append(h("h2", {}, "Tropfen" + (cid ? " – " + chanName(cid) : "")));
        if (hint) root.append(h("div", { class: "trpf-warn" }, hint));
        if (cid) {
          const sel = krSelect(cid, true);
          sel.onchange = () => {
            setChan(cid, { kr: sel.value || void 0 });
            hint = null;
            draw();
          };
          root.append(
            h("h3", {}, "Dieser Kanal"),
            h(
              "label",
              {},
              h("input", { type: "checkbox", checked: isOn(cid), onchange: (e) => {
                if (e.target.checked && !sendOk) {
                  e.target.checked = false;
                  return toggle(cid);
                }
                setChan(cid, { on: e.target.checked });
                draw();
              } }),
              " Meine Nachrichten hier verschlüsseln (🔒 in der Chat-Leiste)"
            ),
            h("label", {}, "Schlüsselbund:", sel)
          );
          if ((chanKr(cid) || STD) === STD && isOn(cid)) root.append(h("div", { class: "trpf-warn" }, "Standard-Schlüssel sind öffentlich (stehen in der Tropfen-Hilfe) – nur Tarnung, keine Geheimhaltung."));
          root.append(
            h("button", { class: "pri", onclick: () => sendFile(cid) }, "📎 Datei verschlüsseln & senden …"),
            h("button", { onclick: () => sendStego(cid) }, "🖼 Datei im Bild verstecken & senden …")
          );
        }
        root.append(
          h("h3", {}, "Live-Link (Ton über ein virtuelles Kabel)"),
          h("button", { class: "pri", onclick: () => {
            close && close();
            live.open();
          } }, "📡 Live-Link öffnen …"),
          h("div", { class: "trpf-note" }, "Wie die Live-Leiste der Tropfen-App: Tropfen sendet als „Mikrofon“ in Discord-Voice (über VB-CABLE) und hört mit – verbinden, Text und Dateien in beide Richtungen, mit der App oder einem anderen Plugin.")
        );
        root.append(
          h("h3", {}, "Dateien & Text"),
          h("button", { onclick: () => go({ name: "file" }) }, "📂 Datei entschlüsseln / verschlüsseln …"),
          h("button", { onclick: () => go({ name: "text" }) }, "📝 Text ver-/entschlüsseln …"),
          h("button", { onclick: () => go({ name: "search" }) }, "🔎 In entschlüsselten Nachrichten suchen …")
        );
        root.append(
          h("h3", {}, "Geräte-Sync"),
          h("button", { onclick: () => go({ name: "sync" }) }, "⟳ Schlüsselbunde mit PC/Handy abgleichen …"),
          h("div", { class: "trpf-note" }, syncCfg.letzter ? "Zuletzt abgeglichen: " + syncCfg.letzter : "Noch nicht eingerichtet.")
        );
        root.append(h("h3", {}, "Schlüsselbunde (Personen)"));
        root.append(h("div", { class: "trpf-row" }, h("span", { class: "n" }, STD.name), h("span", { class: "fp" }, "öffentlich")));
        for (const k of keyrings) {
          let armed = false, t = 0;
          const del = h("button", { class: "bad", onclick: () => {
            if (!armed) {
              armed = true;
              del.textContent = T("Wirklich löschen?");
              t = setTimeout(() => {
                armed = false;
                del.textContent = T("Löschen");
              }, 4e3);
              return;
            }
            clearTimeout(t);
            keyrings = keyrings.filter((x) => x !== k);
            saveKeyrings();
            syncSoon();
            idxClear(k.id);
            for (const c of Object.keys(channels)) if (channels[c].kr === k.id) delete channels[c].kr;
            saveChannels();
            cache.clear();
            draw();
          } }, "Löschen");
          root.append(h(
            "div",
            { class: "trpf-row" },
            h("span", { class: "n", title: k.name }, k.name),
            h("span", { class: "fp" }, k.fingerabdruck),
            h("button", { onclick: () => go({ name: "edit", k }) }, "Bearbeiten"),
            h("button", { title: "Einmal-QR: Schlüsselbund per Kamera an ein anderes Gerät geben", onclick: () => go({ name: "qr", k }) }, "▦ QR"),
            h("button", { onclick: async () => download(new TextEncoder().encode(await engine.call("bundleToJson", strip(k))), safeFile(k.name) + ".json", "application/json") }, "Exportieren"),
            del
          ));
        }
        root.append(
          h("button", { class: "pri", onclick: () => go({ name: "edit", k: null }) }, "+ Neuer Schlüsselbund"),
          h("button", { onclick: () => importFiles() }, "Importieren (Tropfen-.json) …"),
          h("button", { onclick: () => go({ name: "paste" }) }, "Einfügen (JSON-Text oder QR-Link) …"),
          status
        );
        root.append(h(
          "div",
          { class: "trpf-note" },
          "Gleiches Format wie die Tropfen-App (gespeicherte Personen in %APPDATA%\\Tropfen\\schluesselbuende). ",
          "Wie in der App unverschlüsselt gespeichert. Schlüssel nie über Discord schicken – persönlich, per USB oder per Tropfen-Tausch."
        ));
        const stSel = h(
          "select",
          { onchange: () => {
            settings.stage = +stSel.value;
            saveSettings();
            refreshButtons();
          } },
          [3, 2, 1].map((s) => h("option", { value: s, selected: stageFor() === s }, s === 3 ? "S3 – höchste Sicherheit (Standard, ein paar Sekunden je Nachricht)" : s === 2 ? "S2 – schnell, stark" : "S1 – nur Tarnung"))
        );
        const limSel = h(
          "select",
          { onchange: () => {
            settings.limit = limSel.value === "auto" ? "auto" : +limSel.value;
            saveSettings();
          } },
          [["auto", `automatisch (jetzt ${limitNow()})`], [2e3, "2000 Zeichen (normal)"], [4e3, "4000 Zeichen (Nitro)"]].map(([v, t]) => h("option", { value: v, selected: String(settings.limit) === String(v) }, t))
        );
        const cb = (key3, text) => h("label", {}, h("input", { type: "checkbox", checked: !!settings[key3], onchange: (e) => {
          settings[key3] = e.target.checked;
          saveSettings();
          cache.clear();
          scanSoon();
        } }), " " + text);
        const langs = languages(customLangs);
        const lgSel = h(
          "select",
          { onchange: () => {
            settings.lang = lgSel.value;
            saveSettings();
            applyLang();
            cache.clear();
            refreshButtons();
            scanSoon();
            draw();
          } },
          [["auto", "automatisch (wie Discord)"], ...Object.entries(langs)].map(([v, n]) => h("option", { value: v, selected: (settings.lang || "auto") === v }, n))
        );
        const lgLoad = h("button", { onclick: async () => {
          const [f] = await pickFiles(".json,application/json");
          if (!f) return;
          try {
            const d = JSON.parse(await f.text());
            if (!validLang(d) || !d.sprache) throw new Error("Das ist keine Tropfen-Sprachdatei.");
            customLangs[String(d.sprache).toLowerCase().slice(0, 12)] = d;
            await host.save("sprachen", customLangs);
            settings.lang = String(d.sprache).toLowerCase().slice(0, 12);
            saveSettings();
            applyLang();
            cache.clear();
            refreshButtons();
            scanSoon();
            draw();
            toast(`Sprache „${d.name || d.sprache}“ geladen.`);
          } catch (e) {
            toast(e.message, true);
          }
        } }, "Sprachdatei laden …");
        const extBox = h(
          "div",
          {},
          exts.map((e, i) => h(
            "div",
            { class: "trpf-row" },
            h("span", { class: "n", title: e.beschreibung }, "🧩 " + e.name + (e.version ? " " + e.version : "")),
            h("button", { class: "bad", onclick: async () => {
              extRaw.splice(i, 1);
              await host.save("erweiterungen", extRaw);
              loadExts(extRaw);
              applyLang();
              draw();
            } }, "Entfernen")
          )),
          h("button", { onclick: async () => {
            const [f] = await pickFiles(".json,application/json");
            if (!f) return;
            try {
              const o = JSON.parse(await f.text());
              const e = parse(o);
              const i = extRaw.findIndex((x) => x.id === e.id);
              if (i >= 0) extRaw[i] = o;
              else extRaw.push(o);
              await host.save("erweiterungen", extRaw);
              loadExts(extRaw);
              applyLang();
              toast(`Erweiterung „${e.name}“ geladen.`);
              draw();
            } catch (e) {
              toast(e.message, true, 6e3);
            }
          } }, "🧩 Erweiterung laden …")
        );
        root.append(h("h3", {}, "Erweiterungen"), extBox, h("div", { class: "trpf-note" }, "Textbausteine, Ersetzungen und Sprachen – eine JSON-Datei, gleich wie in der Tropfen-App (docs/ERWEITERUNGEN.md im Repository). Erweiterungen enthalten keinen Programmcode."));
        root.append(
          h("h3", {}, "Einstellungen"),
          h("label", {}, "Sprache / Language:", lgSel),
          lgLoad,
          h("label", {}, "Bis Stufe:", stSel),
          h("label", {}, "Nachrichtenlänge:", limSel),
          cb("auto", "Empfangene Tropfen-Nachrichten automatisch entschlüsseln"),
          cb("tryAll", "Passt der Kanal-Schlüsselbund nicht: alle anderen probieren"),
          cb("hide", "Geheimtext unter der entschlüsselten Nachricht klein machen"),
          cb("rim", "Farbigen Rand ums Eingabefeld zeigen, solange verschlüsselt wird (mit Stufe und Schlüsselbund)"),
          cb("badge", "Stufe und Schlüsselbund an jeder entschlüsselten Nachricht anzeigen"),
          cb("index", "Entschlüsselte Nachrichten für die Suche merken (nur verschlüsselt gespeichert)")
        );
        root.append(h(
          "div",
          { class: "trpf-note" },
          `Rechenwerk: ${T(engine.mode === "worker" ? "eigener Thread (Discord bleibt flüssig)" : "Hauptthread – S3 nur auf Klick")} · ${host.client}. `,
          "Erwähnungen, Emoji-Kürzel und Links wirken in verschlüsselten Nachrichten nicht. Client-Mods verstoßen gegen die Discord-Nutzungsbedingungen."
        ));
      }
      function viewEdit(k) {
        const f = {};
        const field = (key3, label, val, ph) => (f[key3] = h("input", { type: "text", value: val || "", spellcheck: false, autocomplete: "off", placeholder: ph || "" }), h("label", {}, label, f[key3]));
        const calOn = h("input", { type: "checkbox", checked: !!(k && k.kalender && k.kalender.aktiv) });
        root.append(
          h("h2", {}, k ? `„${k.name}“ bearbeiten` : "Neuer Schlüsselbund"),
          field("name", "Name (Person oder Gruppe)", k && k.name, "z. B. Anna"),
          field("s1_master", "Master S1", k && k.s1_master),
          field("s2_master", "Master S2", k && k.s2_master),
          field("s3_master", "Master S3", k && k.s3_master),
          field("s3_zusatzschluessel", "Zusatzschlüssel (Text, hex:… oder datei:…)", k && k.s3_zusatzschluessel),
          h("label", {}, calOn, " Kalender aktiv"),
          field("datum", "Kalender-Datum (YYYY-MM-DD oder TT.MM.JJJJ, nur wenn aktiv)", k && k.kalender && k.kalender.datum),
          h("button", { onclick: () => {
            f.s1_master.value = genSecret(6);
            f.s2_master.value = genSecret(6);
            f.s3_master.value = genSecret(9);
            f.s3_zusatzschluessel.value = genSecret(9);
          } }, "🎲 Alles zufällig erzeugen"),
          status,
          h(
            "div",
            { style: "text-align:right" },
            back(),
            h("button", { class: "pri", onclick: async () => {
              try {
                say("prüfe …");
                const nk = {
                  name: f.name.value,
                  s1_master: f.s1_master.value,
                  s2_master: f.s2_master.value,
                  s3_master: f.s3_master.value,
                  s3_zusatzschluessel: f.s3_zusatzschluessel.value,
                  kalender: calOn.checked || f.datum.value.trim() ? { aktiv: calOn.checked, datum: f.datum.value.trim() } : null
                };
                await engine.call("bundleParse", JSON.stringify({ format: "Tropfen-Schluesselbund", version: 4, ...strip(nk) }), nk.name);
                const saved = await addKeyring(nk, k && k.id);
                if (cid && !chan(cid).kr) setChan(cid, { kr: saved.id });
                toast(`„${saved.name}“ gespeichert.`);
                go({ name: "main" });
              } catch (e) {
                say(e.message, true);
              }
            } }, "Speichern")
          )
        );
      }
      function viewPaste() {
        const ta = h("textarea", { placeholder: '{"format": "Tropfen-Schluesselbund", …} – oder Einmal-QR-Link' }), name = h("input", { type: "text", placeholder: "Name (falls nicht im JSON)" });
        const code = h("input", { type: "text", placeholder: "Code zum QR (8 Zeichen)", style: "display:none", autocomplete: "off" });
        root.append(
          h("h2", {}, "Schlüsselbund einfügen"),
          ta,
          name,
          code,
          status,
          h(
            "div",
            { style: "text-align:right" },
            back(),
            h("button", { class: "pri", onclick: async () => {
              if (looksLike(ta.value)) {
                try {
                  const r = await qrTake({ engine, used: qrUsed, saveUsed: (l) => host.save("qr_benutzt", l), addKeyring }, ta.value.trim(), code, name.value.trim());
                  if (r.needCode) return say("Dieser QR ist mit einem Code geschützt – bitte den Code eingeben.", true);
                  toast(`„${r.k.name}“ übernommen.`);
                  go({ name: "main" });
                } catch (e) {
                  say(e.message, true);
                }
                return;
              }
              try {
                const k = await engine.call("bundleParse", ta.value, name.value.trim());
                if (!k.name) throw new Error("Bitte einen Namen angeben.");
                await addKeyring(k);
                toast(`„${k.name}“ übernommen.` + (k.warn ? " " + k.warn : ""), !!k.warn);
                go({ name: "main" });
              } catch (e) {
                say(e.message, true);
              }
            } }, "Übernehmen")
          )
        );
      }
      function viewQR(k) {
        root.append(
          h("h2", {}, "▦ Einmal-QR – " + k.name),
          qrShow({ h, T, engine, onError: (e) => say(e.message, true) }, k),
          status,
          h("div", { style: "text-align:right" }, back())
        );
      }
      function viewText() {
        const sel = krSelect(cid, false);
        const inp = h("textarea", { placeholder: "Klartext zum Verschlüsseln – oder Tropfen-Text (S1/S2/S3) zum Entschlüsseln" });
        const out = h("textarea", { readOnly: true, placeholder: "Ergebnis" });
        const kr = () => krById(sel.value) || STD;
        root.append(
          h("h2", {}, "Text ver-/entschlüsseln"),
          h("label", {}, "Schlüsselbund:", sel),
          inp,
          h("button", { class: "pri", onclick: async () => {
            if (!inp.value) return say("Erst Text eingeben.", true);
            say(`verschlüssele (S${stageFor()}) …`);
            try {
              out.value = await engine.call("encode", beforeEncrypt(exts, inp.value), kr(), stageFor());
              say(`🔒 S${stageFor()} mit „${kr().name}“ – ${out.value.length} Zeichen, in der Tropfen-App lesbar.`);
            } catch (e) {
              say(e.message, true);
            }
          } }, `🔒 Verschlüsseln`),
          h("button", { onclick: async () => {
            if (!inp.value.trim()) return say("Erst Tropfen-Text einfügen.", true);
            say("entschlüssele …");
            const stage = guessStage(inp.value);
            let last = null;
            for (const k of [kr(), ...allKeyrings().filter((x) => x !== kr())]) {
              try {
                const r = await engine.call("decode", inp.value, k, !stage);
                out.value = r.plain;
                say(`🔓 S${r.stage} · „${k.name}“`);
                return;
              } catch (e) {
                last = e;
                if (e.kind !== "auth") break;
              }
            }
            out.value = "";
            say(last && last.kind === "auth" ? "Kein Schlüsselbund passt." : last ? last.message : "Fehler", true);
          } }, "🔓 Entschlüsseln"),
          out,
          h("button", { onclick: () => {
            navigator.clipboard?.writeText(out.value);
            say("Kopiert.");
          } }, "Ergebnis kopieren"),
          status,
          h("div", { style: "text-align:right" }, back())
        );
      }
      function viewFile() {
        const sel = krSelect(cid, false), res = h("div", { class: "trpf-box", style: "display:none" });
        const busy = (t) => {
          res.style.display = "";
          res.className = "trpf-box wait";
          res.textContent = T(t);
        };
        root.append(
          h("h2", {}, "Dateien"),
          h("h3", {}, "Entschlüsseln (.trpf von der Tropfen-App oder aus Discord)"),
          h("button", { class: "pri", onclick: async () => {
            const [file] = await pickFiles(".trpf,*/*");
            if (!file) return;
            busy(`🔓 ${file.name}: entschlüssele …`);
            try {
              const out = await decryptFileBytes(new Uint8Array(await file.arrayBuffer()), cid);
              res.className = "trpf-box";
              res.replaceChildren(preview(out));
            } catch (e) {
              res.className = "trpf-box err";
              res.textContent = T(e.message);
            }
          } }, "📂 .trpf-Datei wählen & entschlüsseln …"),
          h("h3", {}, "Verschlüsseln"),
          h("label", {}, "Schlüsselbund:", sel),
          h("button", { onclick: async () => {
            const [file] = await pickFiles("*/*");
            if (!file) return;
            const k = krById(sel.value) || STD, st = Math.max(2, stageFor());
            busy(`🔒 ${file.name}: verschlüssele (S${st}) …`);
            try {
              const enc2 = await engine.call("encryptFile", new Uint8Array(await file.arrayBuffer()), file.name, st, k);
              download(enc2, file.name + ".trpf");
              res.className = "trpf-box";
              res.textContent = T(`🔒 ${file.name}.trpf gespeichert (S${st}, „${k.name}“, ${fmtSize(enc2.length)}).`);
            } catch (e) {
              res.className = "trpf-box err";
              res.textContent = T(e.message);
            }
          } }, "🔒 Datei wählen, verschlüsseln & speichern …"),
          h("button", { onclick: async () => {
            const files = await new Promise((res2) => {
              const i = h("input", { type: "file", webkitdirectory: true, multiple: true, style: "position:fixed;left:-9999px", onchange: () => {
                res2([...i.files]);
                i.remove();
              } });
              document.body.append(i);
              i.click();
            });
            if (!files.length) return;
            const k = krById(sel.value) || STD, st = Math.max(2, stageFor()), top = (files[0].webkitRelativePath || files[0].name).split("/")[0] || "Ordner";
            busy(`📁 ${top}: ${files.length} Dateien packen & verschlüsseln (S${st}) …`);
            try {
              const dirs = /* @__PURE__ */ new Set();
              for (const f of files) {
                const p = (f.webkitRelativePath || f.name).split("/");
                for (let i = 1; i < p.length; i++) dirs.add(p.slice(0, i).join("/"));
              }
              const list = [];
              for (const f of files) list.push({ path: f.webkitRelativePath || f.name, data: new Uint8Array(await f.arrayBuffer()), mtime: f.lastModified / 1e3 });
              const tar = await engine.call("tarBuild", list, [...dirs].sort().map((p) => ({ path: p })));
              const enc2 = await engine.call("encryptFile", tar, top + ".tar", st, k, { compress: false, typ: "Ordner (tar)", metaExtra: { ordner: true, dateien: files.length } });
              download(enc2, top + ".trpf");
              res.className = "trpf-box";
              res.textContent = T(`📁 ${top}.trpf gespeichert (${files.length} Dateien, S${st}, ${fmtSize(enc2.length)}) – die Tropfen-App packt ihn wieder als Ordner aus.`);
            } catch (e) {
              res.className = "trpf-box err";
              res.textContent = T(e.message);
            }
          } }, "📁 Ordner wählen, verschlüsseln & speichern …"),
          cid ? h("button", { onclick: () => sendFile(cid, krById(sel.value)) }, "📎 … und gleich in den Chat legen") : null,
          res,
          h("div", { style: "text-align:right" }, back())
        );
      }
      function viewSync() {
        const ARTEN = [["gist", "Privater GitHub-Gist"], ["repo", "Privates GitHub-Repository"], ["server", "Eigener Sync-Server"], ["datei", "Nur Datei (exportieren / importieren)"]];
        const z = syncCfg, inp = (v, ph, type = "text") => h("input", { type, value: v || "", placeholder: ph || "" });
        const art = h("select", {}, ARTEN.map(([k, l]) => h("option", { value: k, selected: (z.art || "gist") === k }, l)));
        const token = inp(z.token, "GitHub-Token bzw. Server-Token", "password"), gid = inp(z.gist_id, "leer = neu anlegen"), repo = inp(z.repo, "besitzer/name"), url = inp(z.url, "http://192.168.1.10:8765/derk"), pw2 = inp(z.pw, "auf allen Geräten gleich", "password");
        const keep = h("input", { type: "checkbox", checked: !!z.pw }), auto = h("input", { type: "checkbox", checked: !!z.auto });
        const rows = {
          gist: [h("label", {}, "Token:", token), h("label", {}, "Gist-ID:", gid)],
          repo: [h("label", {}, "Token:", token), h("label", {}, "Repository:", repo)],
          server: [h("label", {}, "Adresse:", url), h("label", {}, "Token:", token)],
          datei: []
        };
        const box = h("div", {});
        const show = () => box.replaceChildren(...rows[art.value]);
        art.onchange = show;
        show();
        const store2 = () => {
          Object.assign(syncCfg, { art: art.value, token: token.value.trim(), gist_id: gid.value.trim(), repo: repo.value.trim(), url: url.value.trim(), auto: auto.checked });
          if (keep.checked && pw2.value) syncCfg.pw = pw2.value;
          else delete syncCfg.pw;
          saveSync();
        };
        const busy = (t) => say(t);
        root.append(
          h("h2", {}, "Geräte-Sync"),
          h("div", { class: "trpf-note" }, "PC, Handy und Discord teilen einen verschlüsselten Tresor mit deinen gespeicherten Schlüsselbunden – Änderungen und Löschungen wandern mit. Am Ablageort liegen nur verschlüsselte Daten. In der Tropfen-App: „⟳ Geräte-Sync…“ mit demselben Ort und Passwort. (Cloud-Ordner wie OneDrive kann Discord nicht selbst lesen – dafür in der App den Ordner nehmen und hier Gist/Server, oder Datei exportieren/importieren.)"),
          h("label", {}, "Ablageort:", art),
          box,
          h("label", {}, "Sync-Passwort:", pw2),
          h("label", {}, keep, " Passwort hier merken (wie die Schlüsselbunde unverschlüsselt im Discord-Speicher)"),
          h("label", {}, auto, " beim Start und nach jeder Änderung automatisch abgleichen"),
          h("button", { class: "pri", onclick: async () => {
            store2();
            if (art.value === "datei") return say("Bei „Nur Datei“ die Knöpfe Exportieren/Importieren nehmen.", true);
            busy("Gleiche ab … (Schlüssel aus dem Passwort ableiten, Ablage lesen/schreiben)");
            try {
              const r = await runSync(false, pw2.value);
              say("✓ " + syncMsg(r.stats) + (r.gist_id && !gid.value ? ` Gist-ID für die anderen Geräte: ${r.gist_id}` : ""));
              gid.value = syncCfg.gist_id || "";
            } catch (e) {
              say("⚠ " + e.message, true);
            }
          } }, "⟳ Jetzt abgleichen"),
          h("button", { onclick: async () => {
            store2();
            if (!pw2.value) return say("Bitte das Sync-Passwort eingeben.", true);
            busy("Exportiere …");
            try {
              const r = await engine.call("sync_export", keyrings, syncCfg.dev, pw2.value);
              syncCfg.dev = r.dev;
              saveSync();
              download(r.blob, "tropfen-sync.trps");
              say("✓ tropfen-sync.trps gespeichert – auf dem anderen Gerät importieren (gleiches Passwort).");
            } catch (e) {
              say("⚠ " + e.message, true);
            }
          } }, "Tresor exportieren …"),
          h("button", { onclick: async () => {
            store2();
            if (!pw2.value) return say("Bitte das Sync-Passwort des anderen Geräts eingeben.", true);
            const [file] = await pickFiles(".trps,*/*");
            if (!file) return;
            busy("Importiere …");
            try {
              const r = await engine.call("sync_run", keyrings, syncCfg.dev, [new Uint8Array(await file.arrayBuffer())], pw2.value);
              adoptKeyrings(r.keyrings, r.dev);
              saveSync();
              say("✓ " + syncMsg(r.stats));
            } catch (e) {
              say("⚠ " + e.message, true);
            }
          } }, "Tresor importieren …"),
          status,
          h("div", { class: "trpf-note" }, syncCfg.letzter ? "Zuletzt abgeglichen: " + syncCfg.letzter : ""),
          h("div", { style: "text-align:right" }, back())
        );
      }
      function viewSearch() {
        const q = h("input", { type: "text", placeholder: 'Suchbegriff …  ("genaue Worte", -ohne, kanal:name, von:1.1.2026, bis:31.1.2026)', value: view.q || "" });
        const list = h("div", { class: "trpf-hits" }), info = h("div", { class: "trpf-note" });
        let t = 0;
        const run = async () => {
          view.q = q.value;
          await idxLoad();
          const hits = search(idx.values(), q.value, chanName);
          list.replaceChildren(...hits.map((e) => {
            const [a, b, c] = snippet(e.text, q.value);
            const kr = krById(e.kid);
            return h(
              "div",
              {
                class: "trpf-hit",
                tabindex: 0,
                role: "button",
                onclick: () => {
                  if (jumpTo(e)) {
                    close && close();
                  } else toast("Springen ging nicht – Kanal öffnen und hochscrollen.", true);
                },
                onkeydown: (ev) => {
                  if (ev.key === "Enter") ev.target.click();
                }
              },
              h("div", { class: "trpf-hit-h" }, chanName(e.cid) + " · " + new Date(e.t).toLocaleString() + (kr ? " · 🔑 " + kr.name : "")),
              h("div", { "data-notr": "1" }, document.createTextNode(a), b ? h("mark", {}, document.createTextNode(b)) : "", document.createTextNode(c))
            );
          }));
          info.textContent = T(q.value.trim() ? `${hits.length}${hits.length >= 200 ? "+" : ""} Treffer · ${idx.size} Nachrichten im Index` : `${idx.size} entschlüsselte Nachrichten im Index.`);
        };
        q.oninput = () => {
          clearTimeout(t);
          t = setTimeout(run, 150);
        };
        let armed = false;
        const wipe = h("button", { class: "bad", onclick: async () => {
          if (!armed) {
            armed = true;
            wipe.textContent = T("Wirklich den ganzen Index löschen?");
            setTimeout(() => {
              armed = false;
              wipe.textContent = T("Index löschen");
            }, 4e3);
            return;
          }
          await idxClear();
          run();
        } }, "Index löschen");
        root.append(
          h("h2", {}, "🔎 Suchen"),
          q,
          info,
          list,
          h("div", { class: "trpf-note" }, settings.index ? "Gemerkt wird jede Nachricht, die Tropfen entschlüsselt hat – gespeichert nur verschlüsselt mit dem jeweiligen Schlüsselbund, höchstens " + MAX_ENTRIES + " Nachrichten." : "Das Merken ist in den Einstellungen ausgeschaltet – gesucht wird nur im bisherigen Index."),
          h("div", { style: "display:flex;gap:6px;justify-content:space-between" }, wipe, back())
        );
        run();
      }
      function draw() {
        root.replaceChildren();
        status.textContent = "";
        if (view.name === "edit") viewEdit(view.k);
        else if (view.name === "paste") viewPaste();
        else if (view.name === "text") viewText();
        else if (view.name === "file") viewFile();
        else if (view.name === "sync") viewSync();
        else if (view.name === "search") viewSearch();
        else if (view.name === "qr") viewQR(view.k);
        else viewMain();
        if (close && view.name === "main") root.append(h("div", { style: "text-align:right" }, h("button", { onclick: close }, "Schließen")));
      }
      draw();
      return root;
    }
    const live = createLiveUI({
      h,
      t: (s) => T(s),
      toast,
      download,
      allKeyrings,
      krById,
      chanKr,
      curCid,
      addKeyring,
      getSettings: () => settings,
      host,
      stage: () => stageFor(),
      saveSettings: () => saveSettings(),
      get keyrings() {
        return keyrings;
      }
    });
    async function importFiles() {
      const files = await pickFiles(".json,.txt,application/json", true);
      let n = 0;
      const msgs = [];
      for (const file of files) {
        try {
          const k = await engine.call("bundleParse", await file.text(), file.name.replace(/\.(json|txt)$/i, "").replace(/_[0-9a-f]{8}$/, ""));
          await addKeyring(k);
          n++;
          if (k.warn) msgs.push(`${k.name}: ${k.warn}`);
        } catch (e) {
          msgs.push(`${file.name}: ${e.message}`);
        }
      }
      if (files.length) toast(`${n} Schlüsselbund${n === 1 ? "" : "e"} übernommen.` + (msgs.length ? " " + msgs.join(" · ") : ""), msgs.length > 0, 7e3);
      document.querySelectorAll(".trpf-bg").forEach((b) => b.close && b.close());
      if (files.length) openPanel(curCid());
    }
    async function sendStego(cid) {
      const [file] = await pickFiles("*/*");
      if (!file) return;
      const cov = await new Promise((res) => {
        const bg = modal(h(
          "div",
          {},
          h("h3", {}, "🖼 Tarn-Bild"),
          h("div", { class: "trpf-note" }, `Datei: ${file.name}. In welchem Bild soll sie versteckt werden? (Foto, JPG, PNG, WebP … – zu kleine Bilder werden automatisch vergrößert)`),
          h(
            "div",
            { class: "trpf-row" },
            h("button", { class: "pri", onclick: async () => {
              const [c] = await pickFiles("image/*");
              bg.close();
              res(c || null);
            } }, "🖼 Bild wählen …"),
            h("button", { onclick: () => {
              bg.close();
              res(null);
            } }, "Ohne eigenes Bild (Farbbild)")
          )
        ));
      });
      const st = Math.max(2, stageFor()), kr = chanKr(cid) || STD;
      toast(`🔒 ${file.name}: verschlüssele (S${st}) …`, false, 6e4);
      try {
        const enc2 = await engine.call("encryptFile", new Uint8Array(await file.arrayBuffer()), file.name, st, kr);
        const img = cov ? await imageFromFile(new Uint8Array(await cov.arrayBuffer()), cov.type) : cover(enc2.length);
        const png = embed(img, enc2);
        const name = cov ? cov.name.replace(/\.[^.]+$/, "") + ".png" : "bild.png";
        toastEl && toastEl.remove();
        document.querySelectorAll(".trpf-bg").forEach((b) => b.close ? b.close() : b.remove());
        const out = new File([png], name, { type: "image/png" });
        if (!await host.upload(out, cid)) {
          download(png, name, "image/png");
          toast("Hochladen ging nicht automatisch – das Bild wurde gespeichert, bitte in den Chat ziehen.", true, 7e3);
        } else toast(`🖼 ${name} liegt im Chat bereit – mit Enter senden. Empfänger: „🔍 Versteck prüfen“ unter dem Bild.`, false, 7e3);
      } catch (e) {
        toast(e.message, true, 8e3);
      }
    }
    async function sendFile(cid, kr) {
      const [file] = await pickFiles("*/*");
      if (!file) return;
      const st = Math.max(2, stageFor());
      kr = kr || chanKr(cid) || STD;
      toast(`🔒 ${file.name}: verschlüssele (S${st}) …`, false, 6e4);
      try {
        const enc2 = await engine.call("encryptFile", new Uint8Array(await file.arrayBuffer()), file.name, st, kr);
        const out = new File([enc2], file.name + ".trpf", { type: "application/octet-stream" });
        toastEl && toastEl.remove();
        document.querySelectorAll(".trpf-bg").forEach((b) => b.close ? b.close() : b.remove());
        if (!await host.upload(out, cid)) {
          download(enc2, out.name);
          toast("Hochladen ging nicht automatisch – die .trpf-Datei wurde gespeichert, bitte in den Chat ziehen.", true, 7e3);
        } else toast(`📎 ${out.name} liegt im Chat bereit – mit Enter senden.`);
      } catch (e) {
        toast("Datei: " + e.message, true, 7e3);
      }
    }
    return {
      async start() {
        alive = true;
        await loadAll();
        styleEl = h("style", { id: "tropfen-css" }, CSS + LIVE_CSS);
        document.head.append(styleEl);
        await engine.start();
        sendOk = patchSending();
        if (!sendOk) toast("Tropfen: Senden ließ sich nicht einbinden (Discord-Update?) – Entschlüsseln geht trotzdem.", true, 8e3);
        observer = new MutationObserver(scanSoon);
        observer.observe(document.body, { childList: true, subtree: true });
        scan();
        setTimeout(() => idxLoad(), 2500);
        if (syncReady()) setTimeout(() => runSync(true).catch(() => {
        }), 4e3);
        if (settings.notice !== 1) setTimeout(() => showNotice(), 1500);
      },
      stop() {
        alive = false;
        clearTimeout(syncTimer);
        if (idxDirty.size) idxSave().catch(() => {
        });
        try {
          live.stop();
        } catch {
        }
        for (const u of unpatch.splice(0)) {
          try {
            u();
          } catch {
          }
        }
        observer && observer.disconnect();
        observer = null;
        styleEl && styleEl.remove();
        document.querySelectorAll(".trpf-btn,.trpf-box,.trpf-bg,.trpf-toast,.trpf-float,.trpf-live").forEach((e) => e.remove());
        document.querySelectorAll("[data-trpf-hide]").forEach((e) => e.removeAttribute("data-trpf-hide"));
        engine.stop();
        cache.clear();
        queue.length = 0;
      },
      settingsPanel() {
        const root = h("div", { class: "trpf-panel", style: "width:auto;max-height:none;box-shadow:none" });
        buildPanel(root, null, null, null);
        return root;
      },
      _engine: engine,
      _openPanel: openPanel,
      _runSync: runSync,
      get _keyrings() {
        return keyrings;
      },
      _stats: stats,
      _live: live,
      _idx: idx,
      _idxSave: () => idxSave(),
      get _exts() {
        return exts;
      }
    };
  }
  var MIME = {
    png: "image/png",
    jpg: "image/jpeg",
    jpeg: "image/jpeg",
    gif: "image/gif",
    webp: "image/webp",
    avif: "image/avif",
    bmp: "image/bmp",
    svg: "image/svg+xml",
    mp4: "video/mp4",
    webm: "video/webm",
    mov: "video/quicktime",
    mkv: "video/x-matroska",
    mp3: "audio/mpeg",
    ogg: "audio/ogg",
    opus: "audio/ogg",
    wav: "audio/wav",
    m4a: "audio/mp4",
    flac: "audio/flac",
    txt: "text/plain",
    md: "text/plain",
    csv: "text/plain",
    log: "text/plain",
    json: "text/plain",
    pdf: "application/pdf"
  };
  function mimeOf(name) {
    return MIME[(name.split(".").pop() || "").toLowerCase()] || "application/octet-stream";
  }
  function fmtSize(n) {
    for (const [u, d] of [["GiB", 2 ** 30], ["MiB", 2 ** 20], ["KiB", 1024]]) if (n >= d) return (n / d).toFixed(1).replace(".", ",") + " " + u;
    return n + " Byte";
  }
  async function uploadVia(uploadHandler, channelStore, file, cid) {
    try {
      if (uploadHandler && typeof uploadHandler.promptToUpload === "function" && channelStore) {
        const ch = channelStore.getChannel(cid);
        if (ch) {
          uploadHandler.promptToUpload([file], ch, 0);
          return true;
        }
      }
    } catch (e) {
      console.warn("[Tropfen] promptToUpload", e);
    }
    try {
      const box = document.querySelector('form [role="textbox"]');
      if (!box) return false;
      const dt = new DataTransfer();
      dt.items.add(file);
      box.focus();
      box.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true }));
      return true;
    } catch {
      return false;
    }
  }

  // src/bd.js
  var W = () => BdApi.Webpack;
  function byKeys(...keys) {
    const w = W();
    try {
      if (w.getByKeys) return w.getByKeys(...keys);
    } catch {
    }
    try {
      return w.getModule((w.Filters.byKeys || w.Filters.byProps)(...keys));
    } catch {
      return null;
    }
  }
  function store(name) {
    try {
      return W().getStore(name);
    } catch {
      return null;
    }
  }
  var Tropfen = class {
    start() {
      const host = {
        client: "BetterDiscord",
        load: async (k) => BdApi.Data.load("Tropfen", k),
        save: async (k, v) => BdApi.Data.save("Tropfen", k, v),
        messageActions: () => byKeys("sendMessage", "editMessage"),
        uploadActions: () => byKeys("uploadFiles", "cancel") || null,
        messageStore: () => store("MessageStore"),
        channelStore: () => store("ChannelStore"),
        selectedChannelId: () => store("SelectedChannelStore")?.getChannelId(),
        currentUserId: () => store("UserStore")?.getCurrentUser()?.id,
        userStore: () => store("UserStore"),
        audioActions: () => byKeys("setInputDevice", "setEchoCancellation"),
        mediaEngineStore: () => store("MediaEngineStore"),
        patch: (obj, name, wrapper) => BdApi.Patcher.instead("Tropfen", obj, name, (self2, args, orig) => wrapper((...a) => orig.apply(self2, a), args)),
        async fetchBytes(url) {
          try {
            const r2 = await fetch(url);
            if (r2.ok) return new Uint8Array(await r2.arrayBuffer());
          } catch {
          }
          const r = await BdApi.Net.fetch(url);
          if (!r.ok) throw new Error("Download fehlgeschlagen (" + r.status + ")");
          return new Uint8Array(await r.arrayBuffer());
        },
        async http(method, url, headers = {}, body) {
          const r = await BdApi.Net.fetch(url, { method, headers, body });
          const hd = {};
          try {
            r.headers.forEach((v, k) => {
              hd[k.toLowerCase()] = v;
            });
          } catch {
          }
          return { status: r.status, headers: hd, body: new Uint8Array(await r.arrayBuffer()) };
        },
        navigate: (path) => {
          const r = byKeys("transitionTo", "replaceWith");
          if (!r) return false;
          r.transitionTo(path);
        },
        locale: () => store("LocaleStore")?.locale,
        upload: (file, cid) => uploadVia(byKeys("promptToUpload"), store("ChannelStore"), file, cid)
      };
      this.t = createTropfen(host);
      this.t.start().catch((e) => {
        console.error("[Tropfen]", e);
        BdApi.UI?.showToast?.("Tropfen: " + e.message, { type: "error" });
      });
    }
    stop() {
      try {
        this.t && this.t.stop();
      } finally {
        BdApi.Patcher.unpatchAll("Tropfen");
        this.t = null;
      }
    }
    getSettingsPanel() {
      return this.t ? this.t.settingsPanel() : document.createTextNode("Plugin erst aktivieren.");
    }
  };
  return __toCommonJS(bd_exports);
})();
module.exports = __TropfenBD.default;
