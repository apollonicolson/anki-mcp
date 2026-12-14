(ns study.card
  "Clojure in Anki cards. Loaded by a template as the media file _clj-card.js.

  <script type=\"text/clojure\"> … </script>  evaluated in SCI; hiccup it returns is
                                             rendered in its place.
  <pre class=\"clj\"> … </pre>                highlighted; with data-run it gets a Run
                                             button and can be edited; with data-try it
                                             is only a Try it button until tapped.
  In a script: (field \"Name\") is the text of the element with data-field=\"Name\",
  state is an atom, and returning a function re-renders it when state changes."
  (:require [clojure.string :as str]
            [replicant.dom :as r]
            [sci.core :as sci]))

(def special
  (set (str/split "def defn defn- defmacro defmulti defmethod defprotocol defrecord deftype defonce let letfn if if-not if-let if-some when when-not when-let when-some cond condp case do doseq dotimes for loop recur fn quote var throw try catch finally new set! ns require import in-ns and or not lazy-seq binding declare" #" ")))

(def token
  #";[^\n]*|\"(?:\\[\s\S]|[^\"\\])*\"?|\\(?:newline|space|tab|return|[\s\S])|[()\[\]{}]|[^\s()\[\]{}\",;]+|[\s,]+")

(defn highlight
  "Source text as spans: rainbow brackets, comments, strings, keywords, numbers."
  [src]
  (let [depth (volatile! 0)
        bracket (fn [t] [:span {:class (str "p" (mod @depth 6))} t])]
    (for [t (re-seq token src)]
      (case (first t)
        ("(" "[" "{") (let [s (bracket t)] (vswap! depth inc) s)
        (")" "]" "}") (do (vswap! depth #(max 0 (dec %))) (bracket t))
        ";" [:span.t-cmt t]
        "\"" [:span.t-str t]
        ":" [:span.t-key t]
        (cond (special t) [:span.t-kw t]
              (re-find #"^[+-]?\d" t) [:span.t-num t]
              :else t)))))

(defn new-context [state]
  (sci/init {:namespaces {'user {'field (fn [k] (some-> (js/document.querySelector (str "[data-field=\"" k "\"]")) .-textContent str/trim))
                                 'state state}}
             :classes {'js js/globalThis :allow :all}}))

(defn printed [ctx v]
  ((sci/eval-form ctx '(fn [v] (pr-str v))) v))

(defn run-source
  "Evaluate every form. Returns [{:form text, :value text} or {:form text, :error text}], going on after an error as a REPL does."
  [src]
  (let [ctx (new-context (atom nil))
        reader (sci/source-reader src)]
    (loop [acc []]
      (let [out (volatile! "")
            step (try
                   (let [[form text] (sci/parse-next+string ctx reader)]
                     (if (= form ::sci/eof)
                       :done
                       (try
                         (let [v (sci/binding [sci/print-fn #(vswap! out str %)
                                               sci/print-length 50]
                                   (printed ctx (sci/eval-form ctx form)))]
                           {:form (str/trim text) :out @out :value v})
                         (catch :default e {:form (str/trim text) :out @out :error (ex-message e)}))))
                   (catch :default e {:form "" :error (ex-message e)}))]
        (cond (= step :done) acc
              (= "" (:form step)) (conj acc step) ; the reader failed, so the rest is unreadable
              :else (recur (conj acc step)))))))

(defn squash [s] (str/replace s #"\s" ""))

(defn combine
  "JVM answers recorded for the original code, up to the first form that was edited; SCI after that.
  SCI still evaluates every form, because later ones need the earlier definitions."
  [src {:keys [original recorded]}]
  (if (and recorded (= (squash src) (squash original)) (not-any? :varies recorded))
    recorded
    (let [live (run-source src)
          same (count (take-while true? (map #(= (squash (:form %1)) (squash (:form %2))) live recorded)))]
      (map-indexed (fn [i step]
                     (if (and (< i same) (not (:varies (recorded i))))
                       (recorded i)
                       (assoc step :live true)))
                   live))))

(defn results-view
  "Printed output and values. A def says nothing, and one lone form need not be repeated.
  On a card with JVM answers, the ones that are not from the JVM say so."
  [results recorded]
  (let [shown (remove #(and (empty? (:out %)) (some-> (:value %) (str/starts-with? "#'"))) results)]
    [:pre.clj.clj-result {:data-done "1"}
     (if (empty? shown)
       [:span.t-cmt ";; nothing to show"]
       (interpose "\n\n"
         (for [{:keys [form out value error live]} shown]
           [:span
            (when (next shown) (list (highlight form) "\n"))
            (when (seq out) [:span.t-str (str/trim-newline out) "\n"])
            (if error
              [:span.clj-error (str/replace error #"(?m)^" ";; ")]
              [:span.t-cmt ";;=> " value])
            (when (and live recorded) [:span.clj-live "ClojureScript"])])))]))

(defn runner [{:keys [src open editing results recorded] :as card} update!]
  (let [run! #(update! assoc :open true :results (combine % card))]
    (if-not open
      [:button.clj-run {:on {:click #(run! src)}} "Try it"]
      [:div
       (if editing
         [:textarea.clj {:rows (inc (count (str/split-lines src)))
                         :spellcheck false :autocapitalize "off" :autocorrect "off" :autocomplete "off"
                         :style {:width "100%" :box-sizing "border-box"}
                         :replicant/on-mount #(.focus (:replicant/node %))
                         :on {:input #(update! assoc :src (.. % -target -value))
                              :keydown (fn [e]
                                         (.stopPropagation e)
                                         (when (and (= "Enter" (.-key e)) (or (.-metaKey e) (.-ctrlKey e)))
                                           (.preventDefault e)
                                           (run! (.. e -target -value))))}}
          src]
         [:pre.clj {:data-done "1" :title "Click to edit" :on {:click #(update! assoc :editing true)}} (highlight src)])
       [:button.clj-run {:on {:click #(run! src)}} "Run"]
       (when results (results-view results recorded))])))

(defn mount!
  "Render (view value) into el now and whenever the atom changes."
  [el state view]
  (letfn [(draw [] (r/render el (view @state)))]
    (add-watch state ::draw (fn [_ _ _ _] (draw)))
    (draw)))

(defn replace-with-div! [el]
  (let [div (js/document.createElement "div")]
    (.replaceWith el div)
    div))

(defn recording
  "What cljs/record.clj stored on the note: [{:form :value :out :error :varies}]."
  []
  (when-let [el (js/document.querySelector "[data-jvm]")]
    (js->clj (js/JSON.parse (.getAttribute el "data-jvm")) :keywordize-keys true)))

(defn ^:export run
  "Process the card now on screen."
  []
  (doseq [el (js/document.querySelectorAll "pre.clj:not([data-done])")]
    (let [src (.-textContent el)
          later (.getAttribute el "data-try")
          flag (or later (.getAttribute el "data-run"))
          recorded (when flag (recording))]
      (cond
        (and flag (or recorded (not (str/includes? flag "jvm-only"))))
        (let [state (atom {:src src :original src :recorded recorded :open (nil? later)})]
          (mount! (replace-with-div! el) state (fn [s] (runner s (partial swap! state)))))

        later (.remove el)

        :else
        (do (set! (.. el -dataset -done) "1")
            (set! (.-textContent el) "")
            (r/render el [:span (highlight src)])))))
  (doseq [el (js/document.querySelectorAll "script[type='text/clojure']")]
    (let [src (.-textContent el), div (replace-with-div! el), state (atom nil)]
      (try
        (let [v (sci/eval-string* (new-context state) src)]
          (cond (fn? v) (mount! div state (fn [_] (v)))
                (vector? v) (r/render div v)))
        (catch :default e
          (r/render div [:pre.clj-error (ex-message e)]))))))

(defn init []
  (set! js/globalThis.CljCard #js {:run run})
  (run))
