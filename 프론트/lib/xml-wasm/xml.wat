;; xml.wat — XML 무결성 파서(WebAssembly). 개인정보가 아니라 '구조'를 본다.
;;   check(ptr,len) -> 태그 깊이가 균형이고 '<' '>'가 어긋나지 않으면 요소 수, 아니면 -1.
;;   DB 없이 바이트만으로 장부 XML 의 구조가 '참'인지(무결성) 확인한다.
(module
  (memory (export "mem") 1)
  (func (export "check") (param $ptr i32) (param $len i32) (result i32)
    (local $i i32) (local $c i32) (local $depth i32) (local $elems i32)
    (local $inTag i32) (local $next i32)
    (local.set $i (local.get $ptr))
    (local.set $depth (i32.const 0))
    (local.set $elems (i32.const 0))
    (local.set $inTag (i32.const 0))
    (block $done
      (loop $scan
        (br_if $done (i32.ge_u (local.get $i) (i32.add (local.get $ptr) (local.get $len))))
        (local.set $c (i32.load8_u (local.get $i)))
        (if (i32.eq (local.get $c) (i32.const 60))      ;; '<'
          (then
            (if (local.get $inTag) (then (return (i32.const -1))))
            (local.set $inTag (i32.const 1))
            (local.set $next (i32.load8_u (i32.add (local.get $i) (i32.const 1))))
            (if (i32.eq (local.get $next) (i32.const 47))   ;; '</'
              (then (local.set $depth (i32.sub (local.get $depth) (i32.const 1))))
              (else
                (if (i32.and (i32.ne (local.get $next) (i32.const 63)) (i32.ne (local.get $next) (i32.const 33)))
                  (then
                    (local.set $depth (i32.add (local.get $depth) (i32.const 1)))
                    (local.set $elems (i32.add (local.get $elems) (i32.const 1)))))))
            (if (i32.lt_s (local.get $depth) (i32.const -1)) (then (return (i32.const -1))))))
        (if (i32.eq (local.get $c) (i32.const 62))      ;; '>'
          (then
            (if (i32.eqz (local.get $inTag)) (then (return (i32.const -1))))
            (if (i32.eq (i32.load8_u (i32.sub (local.get $i) (i32.const 1))) (i32.const 47))  ;; '/>'
              (then (local.set $depth (i32.sub (local.get $depth) (i32.const 1)))))
            (local.set $inTag (i32.const 0))))
        (local.set $i (i32.add (local.get $i) (i32.const 1)))
        (br $scan)))
    (if (i32.ne (local.get $depth) (i32.const 0)) (then (return (i32.const -1))))
    (if (local.get $inTag) (then (return (i32.const -1))))
    (local.get $elems))
)
