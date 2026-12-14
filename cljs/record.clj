;; What a JVM REPL answers, form by form: clojure -M record.clj sources.json results.json
;; sources: {id: source}. Each source runs twice in a fresh `user` namespace; an answer that
;; differs between runs (random, object ids) is left out, and the card evaluates it live.
(ns record
  (:require [clojure.data.json :as json] [clojure.main :as main] [clojure.string :as str])
  (:import (clojure.lang LineNumberingPushbackReader) (java.io StringReader StringWriter)))

(defn error-text
  "The message a REPL would print, without the numbers it gives to anonymous code."
  [e phase]
  (-> (if (:clojure.error/phase (ex-data e)) e (ex-info "" {:clojure.error/phase phase} e))
      Throwable->map main/ex-triage main/ex-str
      (str/replace "record.clj" "REPL")
      (str/replace #" \([^()\n]* is in (unnamed )?module [^()\n]*\)" "")
      (str/replace #"(eval|fn--)\d+" "$1") (str/replace #"\nnull\n?$" "") str/trim))

(defn attempt [phase f]
  (try {:value (f)} (catch Throwable e {:error (error-text e phase)})))

(defn answer [form]
  (let [out (StringWriter.)
        r (binding [*out* out]
            (let [r (attempt :execution #(eval form))]
              (if (:error r) r (attempt :print-eval-result #(pr-str (:value r))))))]
    (cond-> r (seq (str out)) (assoc :out (str out)))))

(defn run-source [src]
  (remove-ns 'user)
  (binding [*ns* (create-ns 'user) *print-length* 50 *file* "REPL" *data-readers* *data-readers*]
    (refer-clojure)
    (let [in (LineNumberingPushbackReader. (StringReader. src))]
      (loop [acc []]
        (let [step (try (let [[form text] (read+string {:eof ::end} in)]
                          (if (= form ::end) :done (assoc (answer form) :form (str/trim text))))
                        (catch Throwable e {:form "" :error (error-text e :read-source) :stop true}))]
          (cond (= step :done) acc
                (:stop step) (conj acc (dissoc step :stop))
                :else (recur (conj acc step))))))))

(defn record [src]
  (let [run #(deref (future (run-source src)) 10000 [{:form "" :error "Timed out"}])]
    (mapv (fn [a b] (if (= a b) a {:form (:form a) :varies true})) (run) (run))))

(let [[in out] *command-line-args*]
  (spit out (json/write-str (update-vals (json/read-str (slurp in)) record)))
  (shutdown-agents))
