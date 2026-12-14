(ns study.check
  "Run card sources outside a browser, to compare them with the printed answer on the card."
  (:require ["fs" :as fs] [study.card :as card]))

(defn main [file]
  (let [in (js->clj (js/JSON.parse (fs/readFileSync file "utf8")))]
    (println (js/JSON.stringify (clj->js (update-vals in card/run-source)) nil 1))))
