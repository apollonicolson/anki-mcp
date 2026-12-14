(ns study.frame
  "Runs inside each card frame of the viewer: audio, maths, keys, height."
  (:require [goog.object :as gobj]))

(defn tell [m] (.postMessage js/parent (clj->js m) "*"))

(defn init []
  (let [qa (js/document.getElementById "qa")
        mathjax (gobj/get js/globalThis "MathJax")
        size #(tell {:height (+ (.-bottom (.getBoundingClientRect qa)) js/scrollY 45)})]
    (js/addEventListener "click"
      (fn [e] (when-let [a (.closest (.-target e) "[data-sound]")]
                (.preventDefault e)
                (.play (js/Audio. (js/encodeURIComponent (.getAttribute a "data-sound")))))))
    (js/addEventListener "keydown"
      (fn [e] (when-not (re-find #"INPUT|TEXTAREA" (.. e -target -tagName))
                (tell {:key (.-key e)}))))
    (-> (gobj/getValueByKeys mathjax "startup" "promise")
        (.then #(.call (gobj/get mathjax "typesetPromise") mathjax #js [qa]))
        (.then size size))
    (.observe (js/ResizeObserver. size) qa)))
