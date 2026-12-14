(ns study.viewer
  "The /view page: a read-only window on the collection. Data comes from tools/view.py."
  (:require [clojure.string :as str]
            [replicant.dom :as r]))

(def defaults {:q "" :order "study" :mode "list" :side "both" :offset "0" :note "" :type "" :at "" :phone "" :night ""})

;; :url is everything a link can carry. The rest is what the server answered.
(defonce app (atom {:url defaults}))

(defn read-url []
  (let [p (js/URLSearchParams. (subs js/location.hash (min 1 (count js/location.hash))))]
    (into {} (for [[k d] defaults] [k (or (.get p (name k)) d)]))))

(defn write-url! [url]
  (let [p (js/URLSearchParams.)]
    (doseq [[k v] url :when (not= v (defaults k))] (.set p (name k) v))
    (js/history.replaceState nil "" (str js/location.pathname (when (seq (str p)) (str "#" p))))))

(defn query [m]
  (str (js/URLSearchParams. (clj->js (into {} (remove (comp #{"" nil} val)) m)))))

(defn api [op args]
  (-> (js/fetch (str "/view/api/" op "?" (query (assoc args :at (get-in @app [:url :at])))))
      (.then #(.json %))
      (.then #(let [r (js->clj % :keywordize-keys true)]
                (if (:error r) (throw (js/Error. (:error r))) r)))))

(defn quoted [s] (str "\"" (str/replace s #"[\"\\*_]" "\\$&") "\""))
(defn num [n] (.toLocaleString n))
(defn page-size [url] (if (= "cards" (:mode url)) 24 60))
(defn offset [url] (js/parseInt (:offset url)))

;; Loading. Each answer is kept only if the URL it was asked for still stands.

(defn fetch! [k op args same?]
  (let [url (:url @app), current? #(same? url (:url @app))]
    (-> (api op args)
        (.then #(when (current?) (swap! app assoc k % :error nil)))
        (.catch #(when (current?) (swap! app assoc k nil :error (ex-message %)))))))

(defn same-keys [& ks] (fn [a b] (= (select-keys a ks) (select-keys b ks))))

(defn load-overview! [] (fetch! :overview "overview" {} (same-keys :at)))

(defn load-note! []
  (when-let [id (not-empty (get-in @app [:url :note]))]
    (fetch! :detail "note" {:id id} (same-keys :note :at))))

(defn load! []
  (let [{:keys [mode type q order] :as url} (:url @app)]
    (if (= mode "types")
      (do (fetch! :samples "samples" {} (same-keys :at))
          (when (seq type) (fetch! :notetype "notetype" {:id type} (same-keys :type :at))))
      (-> (fetch! :page "notes" {:q q :offset (offset url) :limit (page-size url) :order order}
                  (same-keys :q :offset :order :mode :at))
          (.then (fn []
                   (when (and (= "list" mode) (empty? (get-in @app [:url :note])))
                     (swap! app assoc-in [:url :note] (str (get-in @app [:page :notes 0 :id] ""))))
                   (load-note!)))))))

(defn go! [& kvs]
  (swap! app update :url merge (apply hash-map kvs))
  (load!))

(defn search! [q] (go! :q q :offset "0" :note "" :type "" :mode (if (= "cards" (get-in @app [:url :mode])) "cards" "list")))
(defn show! [id] (swap! app assoc-in [:url :note] (str id)) (load-note!))

;; Views

(defn toggle [url k v label]
  [:button {:aria-pressed (str (= v (k url))) :on {:click #(go! k v)}} label])

(defn header [{:keys [url overview]}]
  [:header
   [:input#q {:type "search" :value (:q url) :aria-label "Search"
              :placeholder "Search, same syntax as Anki: deck:PPL tag:ref::aim is:suspended"
              :on {:change #(search! (str/trim (.. % -target -value)))}}]
   [:select {:aria-label "Order" :on {:change #(go! :order (.. % -target -value) :offset "0" :note "")}}
    (for [[v label] [["study" "Study order"] ["newest" "Newest first"] ["oldest" "Oldest first"]]]
      [:option {:value v :selected (= v (:order url))} label])]
   [:div.group
    (for [[v label] [["list" "List"] ["cards" "Cards"] ["types" "Styles"]]]
      [:button {:aria-pressed (str (= v (:mode url)))
                :on {:click #(go! :mode v :type "" :offset "0" :note "")}} label])]
   [:div.group
    (when-not (and (= "types" (:mode url)) (empty? (:type url))) (toggle url :side "both" "Both sides"))
    (toggle url :side "question" "Front")
    (toggle url :side "answer" "Back")]
   [:button {:aria-pressed (str (= "1" (:phone url))) :on {:click #(go! :phone (if (= "1" (:phone url)) "" "1"))}} "Phone width"]
   [:button {:aria-pressed (str (= "1" (:night url))) :on {:click #(go! :night (if (= "1" (:night url)) "" "1"))}} "Dark"]
   [:select {:aria-label "Version"
             :on {:change #(let [at (.. % -target -value)]
                             (go! :at at :q (if (seq at) "changed" "") :offset "0" :note "")
                             (load-overview!))}}
    [:option {:value "" :selected (empty? (:at url))} "Live collection"]
    (for [s (cond->> (:specs overview) (seq (:at url)) (cons (:at url)) true distinct)]
      [:option {:value s :selected (= s (:at url))}
       (str/replace s #"^spec-(\d{4})(\d\d)(\d\d)-(\d\d)(\d\d)\d*-" "Trial $1-$2-$3 $4:$5 ")])]])

(defn row [url {:keys [label title count q depth]}]
  [:button.row {:title (or title label) :class (when (= q (:q url)) "on")
                :style {:padding-left (str (+ 8 (* 14 (or depth 0))) "px")}
                :on {:click #(search! q)}}
   [:span label] [:span.n (num count)]])

(defn deck-totals
  "Cards per deck with its subdecks counted in."
  [decks]
  (reduce (fn [m {:keys [name cards]}]
            (let [path (str/split name #"::")]
              (reduce #(update %1 (str/join "::" (take %2 path)) (fnil + 0) cards) m (range 1 (inc (count path))))))
          {} decks))

(defn nav [{:keys [url overview]}]
  (let [totals (deck-totals (:decks overview))
        rows (for [[name n] (sort totals) :when (pos? n)
                   :let [path (str/split name #"::")]]
               {:label (last path) :title name :count n :depth (dec (count path)) :q (str "deck:" (quoted name)) :top (first path)})
        {library true study false} (group-by #(= "Library" (:top %)) rows)]
    [:nav
     [:h2 "Decks (cards)"]
     (map #(row url %) study)
     (when library [:details [:summary.msg "Library decks"] (map #(row url %) library)])
     [:h2 "Note types (notes)"]
     (for [{:keys [name notes]} (:types overview) :when (pos? notes)]
       (row url {:label name :count notes :q (str "note:" (quoted name))}))]))

(defn frame
  "One side of a card, in its own sandbox. open, if given, makes the whole tile a button."
  [{:keys [url heights]} limit {:keys [card side caption open]}]
  (let [src (str "/view/card?" (query {:id card :side side :night (if (= "1" (:night url)) 1 0) :at (:at url)}))]
    [:figure {:replicant/key src :class (when open "link") :on (when open {:click open})}
     [:figcaption [:span {:title caption} caption] [:span (if (= "question" side) "Front" "Back")]
      (when open [:button "Open"])]
     [:iframe {:src src :sandbox "allow-scripts" :loading "lazy" :title (str caption ", " side)
               :style (when-let [h (get heights src)] {:height (str (-> h (max 80) (min limit)) "px")})}]]))

(defn sides [url] (if (= "both" (:side url)) ["question" "answer"] [(:side url)]))

(defn pager [{:keys [url page]}]
  (let [{:keys [total]} page, at (offset url), size (page-size url)
        step #(go! :offset (str (max 0 (+ at %))) :note "")]
    [:div.pager
     [:span (num (if (pos? total) (inc at) 0)) " to " (num (min total (+ at size))) " of " (num total)]
     [:button {:disabled (zero? at) :on {:click #(step (- size))}} "Back"]
     [:button {:disabled (>= (+ at size) total) :on {:click #(step size)}} "Next"]]))

(defn note-list [{:keys [url page] :as s}]
  [:main#list
   (when page
     (list (pager s)
           (for [{:keys [id title sub type deck suspended]} (:notes page)]
             [:button.item {:replicant/key id :title (str deck "\n" type (when suspended "\nsuspended"))
                            :class [(when suspended "off") (when (= (str id) (:note url)) "on")]
                            :on {:click #(show! id)}}
              [:b title] [:i (if (seq sub) sub type)]])
           (when (> (:total page) (page-size url)) (pager s))))])

(defn detail [{:keys [url detail error] :as s}]
  [:section#detail
   (if-not detail
     [:p.msg (or error (if (get-in s [:page :total]) "No notes match." "Loading"))]
     (let [{:keys [id type type_id fields tags cards]} detail
           {filled true empty false} (group-by #(boolean (seq (:value %))) fields)]
       (list
        (for [{:keys [id template state reviews]} cards]
          [:div.faces (for [side (sides url)]
                        (frame s 900 {:card id :side side
                                      :caption (str template ", " state (when (pos? reviews) (str ", " reviews " reviews")))}))])
        [:div.group
         [:button {:on {:click #(js/fetch (str "/view/api/open?id=" id) #js {:method "POST"})}} "Edit in Anki"]
         [:button {:on {:click #(go! :mode "types" :type (str type_id))}} "Style: " type]]
        [:h3 "Fields"]
        (for [{:keys [name value]} filled] [:div.field [:small name] [:pre value]])
        (when empty [:p.msg "Empty: " (str/join ", " (map :name empty))])
        [:h3 "Tags"]
        (for [t tags] [:button.tag {:on {:click #(search! (str "tag:" (quoted t)))}} t])
        [:p.msg "Note " id ", " (str/join ", " (distinct (map :deck cards)))])))])

(defn wall [{:keys [url page samples notetype error] :as s}]
  (let [tile #(frame s 420 %)]
    [:section#wall
     (cond
       error [:p.msg error]

       (= "cards" (:mode url))
       (when page
         (list (pager s)
               [:div.grid (for [{:keys [id title cards]} (:notes page) :when (seq cards), side (sides url)]
                            (tile {:card (:id (first cards)) :side side :caption title
                                   :open #(go! :mode "list" :note (str id))}))]
               (pager s)))

       (empty? (:type url))
       (when samples
         (list [:p.msg "One card from each of the " (count (:samples samples)) " card layouts in use, most used first."]
               [:div.grid (for [{:keys [type type_id template count card]} (:samples samples)]
                            (tile {:card card :side (if (= "question" (:side url)) "question" "answer")
                                   :caption (str type ": " template " (" (num count) ")")
                                   :open #(go! :type (str type_id))}))]))

       (and samples notetype)
       (let [{:keys [name fields notes templates css]} notetype
             code (fn [title text] (list [:h3 title] [:pre.code text]))]
         (list [:div.group
                [:button {:on {:click #(go! :type "")}} "All styles"]
                [:button {:on {:click #(go! :mode "list" :type "" :note "" :offset "0" :q (str "note:" (quoted name)))}}
                 "Show its " (num notes) " notes"]]
               [:h3 name ": " (str/join ", " fields)]
               [:div.grid (for [{:keys [type_id template card]} (:samples samples) :when (= (str type_id) (:type url)), side (sides url)]
                            (tile {:card card :side side :caption template}))]
               (for [{:keys [name front back]} templates]
                 (list (code (str name ", front") front) (code (str name ", back") back)))
               (code "Styling" css))))]))

(defn page [{:keys [url] :as s}]
  (let [wide (not= "list" (:mode url))]
    [:div.app {:class [(when wide "wide") (when (= "1" (:phone url)) "phone")]}
     (header s) (nav s)
     (if wide (wall s) (list (note-list s) (detail s)))]))

;; Keys and messages from the card frames

(defn key! [k]
  (let [{:keys [url page]} @app
        step ({"ArrowDown" 1 "j" 1 "ArrowUp" -1 "k" -1} k)]
    (when (and step (= "list" (:mode url)))
      (let [ids (mapv (comp str :id) (:notes page))
            i (+ step (.indexOf ids (:note url)))]
        (cond (get ids i) (do (show! (ids i))
                              (some-> (js/document.querySelector ".item.on") (.scrollIntoView #js {:block "nearest"})))
              (and (pos? i) (< (+ (offset url) (count ids)) (:total page)))
              (go! :offset (str (+ (offset url) (page-size url))) :note ""))
        true))))

(defn on-message [e]
  (when-let [f (some #(when (identical? (.-contentWindow %) (.-source e)) %) (js/document.querySelectorAll "iframe"))]
    (let [{:keys [height key]} (js->clj (.-data e) :keywordize-keys true)]
      (when (number? height) (swap! app assoc-in [:heights (.getAttribute f "src")] height))
      (when (string? key) (key! key)))))

(defn render! [s]
  (.toggle (.-classList js/document.documentElement) "night" (= "1" (get-in s [:url :night])))
  (r/render (js/document.getElementById "app") (page s)))

(defn init []
  (add-watch app ::render (fn [_ _ old new]
                            (when (not= (:url old) (:url new)) (write-url! (:url new)))
                            (render! new)))
  (js/addEventListener "message" on-message)
  (js/addEventListener "keydown"
    (fn [e]
      (when-not (.closest (.-target e) "input,select,textarea")
        (if (= "/" (.-key e))
          (do (.preventDefault e) (.focus (js/document.getElementById "q")))
          (when (key! (.-key e)) (.preventDefault e))))))
  (js/addEventListener "hashchange" #(do (swap! app assoc :url (read-url)) (load-overview!) (load!)))
  (swap! app assoc :url (read-url))
  (load-overview!)
  (load!))
