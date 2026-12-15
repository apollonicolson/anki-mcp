(ns study.card
  "Clojure in Anki cards. Loaded by a template as the media file _clj-card.js.

  <script type=\"text/clojure\"> … </script>  evaluated in SCI; hiccup it returns is
                                             rendered in its place.
  <pre class=\"clj\"> … </pre>                highlighted; with data-run it gets a Run
                                             button and can be edited; with data-try it
                                             is only a Try it button until tapped.
  <div class=\"clj-drill\" data-src=\"…\"> … </div>  a generated question. The source ends in a
                                             function of `rnd` ((rnd n) is 0 to n-1) giving
                                             {:ask :show :answer :why}; the answer goes into
                                             .clj-drill-answer. The text inside is a fixed
                                             example, shown only if this file does not load.
  <pre class=\"code\" data-lang=\"zig\"> … </pre> another language, coloured by a worker: its own if it
                                             can run (langs/zig), else the shared one (langs/code); with data-run it can
                                             be run, edited and formatted (data-run=\"answer\":
                                             only on the answer side). data-recorded holds
                                             {stage out exit by}, replayed until the code is edited.
  <pre class=\"keys\" data-goal=\"…\">one| two</pre> Emacs keys to press until the buffer is the goal. | is
                                             point; data-mode is the major mode. Any keys will do.
  In a script: (field \"Name\") is the text of the element with data-field=\"Name\",
  state is an atom, and returning a function re-renders it when state changes."
  (:require [clojure.string :as str]
            [replicant.dom :as r]
            [sci.core :as sci]))

(def special
  (set (str/split "def defn defn- defmacro defmulti defmethod defprotocol defrecord deftype defonce let letfn if if-not if-let if-some when when-not when-let when-some cond condp case do doseq dotimes for loop recur fn quote var throw try catch finally new set! ns require import in-ns and or not lazy-seq binding declare" #" ")))

(def token
  #";[^\n]*|\"(?:\\[\s\S]|[^\"\\])*\"?|\\(?:newline|space|tab|return|[\s\S])|[()\[\]{}]|[^\s()\[\]{}\",;]+|[\s,]+")

;; Emacs Lisp: ?x is a character, and only these words are special forms or common macros.
(def elisp-special
  (set (str/split "defun defmacro defsubst defvar defvar-local defconst defcustom defgroup defface define-minor-mode define-derived-mode cl-defun cl-defstruct cl-defmethod cl-defgeneric lambda let let* letrec if if-let when when-let unless cond pcase pcase-let case while dolist dotimes progn prog1 prog2 and or setq setq-local setf push pop function quote catch throw unwind-protect condition-case ignore-errors save-excursion save-restriction save-match-data with-current-buffer with-temp-buffer interactive require provide declare named-let cl-loop use-package" #" ")))

(def elisp-token
  #";[^\n]*|\"(?:\\[\s\S]|[^\"\\])*\"?|\?(?:\\(?:[CMSHsA]-)*\\?[\s\S]|[^\s\\])|[()\[\]]|[^\s()\[\]\",;]+|[\s,]+")

(defn highlight
  "Source text as spans: rainbow brackets, comments, strings, keywords, numbers."
  ([src] (highlight src token special))
  ([src token special]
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
              (and (= token elisp-token) (re-find #"^\?." t)) [:span.t-str t]
              :else t))))))

(defn new-context [state]
  (sci/init {:namespaces {'user {'field (fn [k] (some-> (js/document.querySelector (str "[data-field=\"" k "\"]")) .-textContent str/trim))
                                 'state state}}
             :aliases {'str 'clojure.string 'set 'clojure.set}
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

;; ---- generated questions

(defn study-day
  "Days since 1970 by the local clock, changing at 4 am as Anki's day does. The two sides of a
  card are separate pages that share nothing reliable on every app, so both compute the seed."
  []
  (let [now (js/Date.)]
    (js/Math.floor (/ (- (.getTime now) (* 60000 (.getTimezoneOffset now)) 14400000) 86400000))))

(defn generator
  "The same seed gives the same numbers (mulberry32)."
  [seed]
  (let [state (volatile! (bit-or seed 0))]
    (fn [n]
      (let [a (vswap! state #(bit-or (+ % 0x6D2B79F5) 0))
            t (js/Math.imul (bit-xor a (unsigned-bit-shift-right a 15)) (bit-or 1 a))
            t (bit-xor t (+ t (js/Math.imul (bit-xor t (unsigned-bit-shift-right t 7)) (bit-or 61 t))))]
        (js/Math.floor (* n (/ (unsigned-bit-shift-right (bit-xor t (unsigned-bit-shift-right t 14)) 0) 4294967296)))))))

(defn question [make src i]
  (make (generator (+ (hash src) (* 7919 (study-day)) (* 104729 i)))))

(defn ask-view [{:keys [ask show]}]
  [:div [:div.clj-ask ask] [:div.clj-show show]])

(defn answer-view [{:keys [answer why]}]
  [:div [:div.clj-show answer] (when why [:div.clj-why why])])

(defn more-view
  "Below the answer: further questions from the same drill, for practice. Nothing is graded."
  [make src {:keys [i shown]} update!]
  [:div.clj-more
   (when (pos? i)
     (let [q (question make src i)]
       [:div (ask-view q)
        (if shown (answer-view q) [:button.clj-run {:on {:click #(update! assoc :shown true)}} "Show answer"])]))
   (when (or shown (zero? i))
     [:button.clj-run {:on {:click #(update! (fn [s] {:i (inc (:i s))}))}} "Another one"])])

(defn drill! [el]
  (let [src (.getAttribute el "data-src")
        answer (js/document.querySelector ".clj-drill-answer:not([data-done])")]
    (set! (.. el -dataset -done) "1")
    (try
      (let [make (sci/eval-string* (new-context (atom nil)) src)
            q (question make src 0)
            put! (fn [target hiccup]
                   (set! (.-textContent target) "")
                   (set! (.. target -dataset -done) "1")
                   (r/render target hiccup))]
        (put! el (ask-view q))
        (when answer
          (put! answer (answer-view q))
          (let [div (js/document.createElement "div"), state (atom {:i 0})]
            (.after answer div)
            (mount! div state #(more-view make src % (partial swap! state))))))
      (catch :default e
        ;; Leave the fixed example and its answer: they match each other.
        (js/console.error "clj-drill" e)))))

;; ---- other languages, each in a worker of its own

(def runnable "Languages whose worker, _<language>-worker.js, can also run and format." #{"zig" "elisp"})
(defn worker-of [lang] (if (runnable lang) lang "code"))

(def workers
  "Worker name -> {:worker :waiting {id fn}}. Kept while the page lives, which is the whole session
  on desktop and AnkiDroid's new study screen, so the compiler starts once."
  (atom {}))

(defn stop! [lang]
  (when-let [{:keys [worker waiting]} (@workers (worker-of lang))]
    (.terminate worker)
    (swap! workers dissoc (worker-of lang))
    (doseq [f (vals waiting)] (f {:stopped true}))))

(defn start-worker
  "Desktop Anki serves media with a policy that forbids scripts and fetches, and a worker takes the policy of the
  file it starts from. Started from a Blob it takes the card's. home is where it finds its other files."
  [w-name]
  (let [file (str (js/URL. (str "_" w-name "-worker.js") js/document.baseURI))
        url (js/URL.createObjectURL
             (js/Blob. #js [(str "self.home = " (js/JSON.stringify file) "; importScripts(self.home);")]
                       #js {:type "text/javascript"}))]
    (js/Worker. url)))

(defn worker! [w-name]
  (or (get-in @workers [w-name :worker])
      (let [w (start-worker w-name)]
        (set! (.-onmessage w)
              (fn [e]
                (let [{:keys [id running] :as answer} (js->clj (.-data e) :keywordize-keys true)
                      f (get-in @workers [w-name :waiting id])]
                  (when-not running (swap! workers update-in [w-name :waiting] dissoc id))
                  (when f (f answer)))))
        (set! (.-onerror w)
              (fn [_]
                (let [waiting (get-in @workers [w-name :waiting])]
                  (swap! workers dissoc w-name)
                  (doseq [f (vals waiting)] (f {:failed "it did not load"})))))
        (swap! workers assoc w-name {:worker w :waiting {}})
        w)))

(def ids (atom 0))

(defn ask!
  "Call f with the worker's answer. A run also calls it with {:running true} as the program starts.
  src is the source, or a map of what the op needs."
  [lang op src f]
  (try
    (let [w (worker! (worker-of lang)), id (swap! ids inc)]
      (swap! workers assoc-in [(worker-of lang) :waiting id] f)
      (.postMessage w (clj->js (merge {:id id :op op :lang lang} (if (map? src) src {:src src})))))
    (catch :default e (f {:failed (ex-message e)}))))

(def time-limit 5000)

(defn run-code! [lang {:keys [src original recorded]} update!]
  (if (and recorded (= src original))
    (update! assoc :result recorded)
    (let [timer (volatile! nil)]
      (update! assoc :busy "Compiling…" :result nil)
      (ask! lang "run" src
            (fn [{:keys [running] :as answer}]
              (if running
                (do (update! assoc :busy "Running…")
                    (vreset! timer (js/setTimeout #(stop! lang) time-limit)))
                (do (js/clearTimeout @timer)
                    (update! assoc :busy nil :result (assoc answer :by "on this device")))))))))

(defn colour! [lang src update!]
  (when-not (= lang "elisp")
    (ask! lang "highlight" src
          (fn [{:keys [spans]}] (when spans (update! assoc :spans {:src src :spans spans}))))))

(defn edit! [lang src update!]
  (update! assoc :src src :result nil)
  (ask! lang "format" src
        (fn [{:keys [problems code]}]
          (when (or problems code)
            (update! (fn [s] (cond-> s (= src (:src s)) (assoc :problems problems))))))))

(defn code-result [{:keys [stage out exit by stopped failed]}]
  [:pre.code.clj-result {:data-done "1"}
   (cond
     stopped [:span.clj-error "Stopped: it ran for more than " (/ time-limit 1000) " seconds."]
     failed [:span.clj-error "Could not run here: " failed]
     :else [:span {:class (when (or (= stage "compile") (not (contains? #{0 nil} exit))) "clj-error")}
            (if (= "" out) "(no output)" out)])
   (when (and by (not stopped) (not failed)) [:div.clj-live {:style {:margin-left 0}} by])])

(defn code-view [lang {:keys [src runs live editing spans problems busy result] :as state} update!]
  [:div
   (if editing
     [:textarea.clj {:rows (inc (count (str/split src #"\n" -1)))
                     :spellcheck false :autocapitalize "off" :autocorrect "off" :autocomplete "off"
                     :style {:width "100%" :box-sizing "border-box"}
                     :value src
                     :replicant/on-mount #(.focus (:replicant/node %))
                     :on {:input #(edit! lang (.. % -target -value) update!)
                          :keydown (fn [e]
                                     (.stopPropagation e)
                                     (when (and (= "Enter" (.-key e)) (or (.-metaKey e) (.-ctrlKey e)))
                                       (.preventDefault e)
                                       (run-code! lang state update!)))}}]
     [:pre.code {:data-done "1"
                 :title (when live "Click to edit")
                 :on (when live {:click #(update! assoc :editing true)})}
      (cond (= lang "elisp") (highlight src elisp-token elisp-special)
            (= src (:src spans)) (for [[c text] (:spans spans)] (if c [:span {:class c} text] text))
            :else src)])
   (when (and editing problems) [:div.clj-error.code-problems problems])
   (when runs
     [:div
      [:button.clj-run {:disabled (some? busy) :on {:click #(run-code! lang state update!)}} (or busy "Run")]
      (when editing
        [:button.clj-run {:on {:click (fn [_]
                                        (ask! lang "format" src
                                              (fn [{:keys [code problems]}]
                                                (if code
                                                  (do (colour! lang code update!)
                                                      (update! assoc :src code :problems nil :editing false))
                                                  (update! assoc :problems problems)))))}}
         "Format"])
      (when busy [:button.clj-run {:on {:click #(stop! lang)}} "Stop"])])
   (when result (code-result result))])

(defn code! [el]
  (let [src (str/trim (.-textContent el))
        lang (.getAttribute el "data-lang")
        recorded (some-> (.getAttribute el "data-recorded") js/JSON.parse (js->clj :keywordize-keys true))
        live (runnable lang)
        runs (case (.getAttribute el "data-run")
               nil false
               "answer" (some? (js/document.getElementById "answer"))
               true)
        state (atom {:src src :original src :recorded recorded
                     :runs (and runs (or live recorded)) :live (and runs live)})
        update! (partial swap! state)]
    (mount! (replace-with-div! el) state #(code-view lang % update!))
    (colour! lang src update!)))

;; ---- Emacs keys

(defn buffer-view
  "Text with point drawn as a block on the character after it, as Emacs does, and the region shaded."
  [before after mark]
  (let [point (count before)
        [from to] (sort [point (if mark (dec mark) point)])
        text (str before after)
        c (get text point)
        shade (fn [a b] (when (< a b) [:span (when (and mark (<= from a) (<= b to)) {:class "region"}) (subs text a b)]))]
    [:pre.code.keys-buffer {:data-done "1"}
     (shade 0 from) (when (< from point) (shade from point))
     [:span.cursor (if (contains? #{nil "\n"} c) " " c)] (when (= "\n" c) "\n")
     (let [next (min (count text) (inc point))]
       (list (when (< next to) (shade next to)) (shade (max next to) (count text))))]))

(defn marked [text]
  (let [i (str/index-of text "|")] [(subs text 0 i) (subs text (inc i))]))

(defn press!
  "Replay every key from the start: Emacs takes about a millisecond, and undoing a key is then just dropping it."
  [{:keys [text mode]} pressed update!]
  (update! assoc :pressed pressed :mods #{})
  (if (empty? pressed)
    (update! dissoc :result)
    (let [timer (volatile! nil)]
      (update! assoc :busy true)
      (ask! "elisp" "keys" {:text text :mode mode :keys (str/join " " pressed)}
            (fn [{:keys [running] :as answer}]
              (if running
                (vreset! timer (js/setTimeout #(stop! "elisp") time-limit))
                (do (js/clearTimeout @timer)
                    (update! (fn [s] (cond-> (dissoc s :busy) (= pressed (:pressed s)) (assoc :result answer)))))))))))

(defn event-key
  "A browser key event as Emacs writes it. Option changes the letter on a Mac, so the key's place is used then."
  [e]
  (let [k (.-key e), code (.-code e)
        base (or ({"Enter" "RET" "Backspace" "DEL" "Tab" "TAB" "Escape" "ESC" " " "SPC" "Delete" "<delete>"
                   "ArrowLeft" "<left>" "ArrowRight" "<right>" "ArrowUp" "<up>" "ArrowDown" "<down>" "Home" "<home>" "End" "<end>"} k)
                 (when (and (.-altKey e) (str/starts-with? code "Key")) (str/lower-case (subs code 3)))
                 (when (and (.-altKey e) (str/starts-with? code "Digit") (not (.-shiftKey e))) (subs code 5))
                 (when (= 1 (count k)) k))]
    (when base (str (when (.-ctrlKey e) "C-") (when (.-altKey e) "M-") base))))

(def key-rows
  ["1 2 3 4 5 6 7 8 9 0" "q w e r t y u i o p" "a s d f g h j k l ;" "z x c v b n m , . /" "< > % @ _ - ( ) \" \\"])

(defn keys-view [{:keys [goal] :as card} {:keys [pressed mods result busy]} update!]
  (let [{:keys [before after mark ran searching problem stopped failed]} result
        add! (fn [k] (press! card (conj pressed k) update!))
        tap! (fn [k] (add! (str (when (mods "C-") "C-") (when (mods "M-") "M-") k)))
        done (and before (not searching) (= goal (str before "|" after)))
        button (fn [label f & [on]] [:button.key {:class (when on "key-on") :on {:click f}} label])
        [b a] (if before [before after] (marked (:text card)))
        [gb ga] (marked goal)]
    [:div.keys-card
     (buffer-view b a mark)
     [:div.keys-label "Goal"]
     (buffer-view gb ga nil)
     [:input.keys-pressed {:value (str/join " " pressed) ;; Keeps a phone's keyboard away. On desktop it would make Qt give 1 to 4
                           ;; and space to the reviewer, which rates the card.
                           :inputmode (if (pos? js/navigator.maxTouchPoints) "none" "text") :autocomplete "off" :spellcheck false
                           :placeholder "Press keys"
                           :on {:input (fn [e] (set! (.. e -target -value) (str/join " " pressed)))
                                :keydown (fn [e]
                                           (.stopPropagation e)
                                           (when-let [k (and (not (.-metaKey e)) (event-key e))]
                                             (.preventDefault e)
                                             (add! k)))}}]
     (cond stopped [:div.clj-error "Stopped: that took too long."]
           failed [:div.clj-error "Could not run here: " failed]
           done [:div.keys-done "Done, in " (count pressed) (if (= 1 (count pressed)) " key" " keys")
                 (for [{:keys [keys command]} ran] [:div.keys-ran keys "  " command])]
           problem [:div.clj-error problem]
           (and busy (nil? before)) [:div.clj-live "Starting Emacs…"])
     [:div.keys-board
      [:div (button "C-" #(update! update :mods (if (mods "C-") disj conj) "C-") (mods "C-"))
       (button "M-" #(update! update :mods (if (mods "M-") disj conj) "M-") (mods "M-"))
       (for [k ["SPC" "RET" "DEL" "ESC"]] (button k #(tap! k)))]
      (for [row key-rows] [:div (for [k (str/split row #" ")] (button k #(tap! k)))])
      [:div (button "Take back" #(press! card (if (seq pressed) (pop pressed) []) update!))
       (button "Start again" #(press! card [] update!))]]]))

(defn keys! [el]
  (let [card {:text (.-textContent el) :goal (.getAttribute el "data-goal") :mode (.getAttribute el "data-mode")}
        state (atom {:pressed [] :mods #{}})]
    (mount! (replace-with-div! el) state #(keys-view card % (partial swap! state)))))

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
  (doseq [el (js/document.querySelectorAll "pre.code[data-lang]:not([data-done])")]
    (code! el))
  (doseq [el (js/document.querySelectorAll "pre.keys:not([data-done])")]
    (keys! el))
  (doseq [el (js/document.querySelectorAll ".clj-drill:not([data-done])")]
    (drill! el))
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
