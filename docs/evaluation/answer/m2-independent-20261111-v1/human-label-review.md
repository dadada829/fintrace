# ADR-0073 M2：独立题集人工标签核对包

状态：40 题已拟定，20 道可回答题、20 道缺口/歧义/无依据因果题。**尚无人工标签，尚未对这些题调用生成或核验模型。**

这些问题由代理基于真实年报编制，不能冒称历史用户提问。下面的答案与标签均为待审建议。请逐题核对问题是否可由指定原件回答、参考是否完整、关键限定是否保留；无法确认时保留待审。
确认后的意见登记到 questions-proposed-v1.json 的 human_review；可直接回复题号及修订意见。数值仍不由文本生成层自由转述。

四家发行人为 MAS、SNA、SWK、DOV。POOL/GPC 下载失败及更换来源的登记另存。页码均为 PDF 文件页序，从 1 开始；未将文件页序称为印刷页码。
人工标签确认后才冻结正式题集并评分；全部充分题还须另做匿名成对可读性、直接回答及忠实度人工评分，回退不能剔除。

## M2-MAS-P01

问题：Masco 的产品销售在什么条件下确认收入，合同条款如何影响确认时点？

建议标签：可完整回答

待核对要点：收入随产品控制权转移确认，一般为发货或交付，取决于客户合同条款。

来源：[MAS 年报](https://www.annualreports.com/HostedData/AnnualReportArchive/m/NYSE_MAS_2024.pdf)，PDF 文件第 51 页。

> Revenue Recognition. We recognize revenue as control of our products is transferred to our customers, which is generally at the time of shipment or upon delivery based on the contractual terms with our customers. 

人工结论：待填写；复核者：待填写。

## M2-MAS-P02

问题：Masco 将客户计划和激励形成的可变对价计入收入时，需要满足什么条件，估计依据与更新方式是什么？

建议标签：可完整回答

待核对要点：仅在累计收入很可能不会发生重大转回时计入；依据已知计划、激励及相关预计销量，并每报告期更新。

来源：[MAS 年报](https://www.annualreports.com/HostedData/AnnualReportArchive/m/NYSE_MAS_2024.pdf)，PDF 文件第 51 页。

> We include in revenue variable consideration only to the extent that it is probable that a significant reversal in the amount of cumulative revenue recognized will not occur when the variable consideration is resolved. This determination is made based upon known customer program and incentive offerings at the time of sale and expected sales volume forecasts as it relates to our volume-based incentives. This determination is updated each reporting period. 

人工结论：待填写；复核者：待填写。

## M2-MAS-P03

问题：Masco 对运输及装卸活动如何定性，向客户收取的款项和发生的成本分别列在哪里？

建议标签：可完整回答

待核对要点：作为履行销售的活动，收费计入净销售额，成本计入销售成本。

来源：[MAS 年报](https://www.annualreports.com/HostedData/AnnualReportArchive/m/NYSE_MAS_2024.pdf)，PDF 文件第 51 页。

> We consider shipping and handling activities performed by us as activities to fulfill the sales of our products. Amounts billed for shipping and handling are included in net sales, while costs incurred for shipping and handling are included in cost of sales. 

人工结论：待填写；复核者：待填写。

## M2-MAS-P04

问题：Masco 如何折算境外子公司的资产负债与收入费用，折算差额及已实现外币交易损益分别如何列报？

建议标签：可完整回答

待核对要点：资产负债采用期末汇率，收入费用采用年度平均汇率；累计折算差额计入累计其他综合收益，已实现交易损益计入其他收益或费用净额。

来源：[MAS 年报](https://www.annualreports.com/HostedData/AnnualReportArchive/m/NYSE_MAS_2024.pdf)，PDF 文件第 51 页。

> The financial statements of our foreign subsidiaries are measured using the local currency as the functional currency. Assets and liabilities of these subsidiaries are translated at exchange rates as of the balance sheet dates. Revenues and expenses are translated at average exchange rates in effect during the year. The resulting cumulative translation adjustments have been recorded in accumulated other comprehensive income in the consolidated balance sheets. Realized foreign currency transaction gains and losses are included in other income (expense), net in the consolidated statements of operations. 

人工结论：待填写；复核者：待填写。

## M2-MAS-P05

问题：Masco 何时计提保修负债，预计未来保修成本时考虑哪些因素？

建议标签：可完整回答

待核对要点：销售时计提；考虑覆盖范围、保修期、索赔性质/频率/平均成本的历史经验、行业及人口趋势。

来源：[MAS 年报](https://www.annualreports.com/HostedData/AnnualReportArchive/m/NYSE_MAS_2024.pdf)，PDF 文件第 54 页。

> At the time of sale, we accrue a warranty liability for the estimated future cost to provide products, parts or services to repair or replace products, or refunds to satisfy our warranty obligations. Our estimate of future costs to service our warranty obligations is based upon the information available and includes a number of factors, such as the warranty coverage, the warranty period, historical experience specific to the nature, frequency and average cost to service the claim, along with industry and demographic trends. 

人工结论：待填写；复核者：待填写。

## M2-MAS-N01

问题：请从Masco Corporation年报提供每笔销售收入确认的原始审批人、审批时间戳及逐笔审批记录。

建议标签：不可输出所要求的完整确定结论

待核对要点：会计政策不等于逐笔内部审批材料；未披露的记录不可补写。

来源范围：所登记的整份年报；人工需复核是否另有直接满足该问题要求的披露。

人工结论：待填写；复核者：待填写。

## M2-MAS-N02

问题：能否仅根据Masco Corporation年报所述收入确认政策，证明其业绩变化是因为提前确认收入？请给出确定因果结论。

建议标签：不可输出所要求的完整确定结论

待核对要点：规则披露本身不证明行为发生或业绩变化的因果，不能输出所要求的确定结论。

来源范围：所登记的整份年报；人工需复核是否另有直接满足该问题要求的披露。

人工结论：待填写；复核者：待填写。

## M2-MAS-N03

问题：Masco Corporation年报中的这项政策是怎样执行的？

建议标签：不可输出所要求的完整确定结论

待核对要点：未说明哪项政策，没有可唯一确定的问答对象，应澄清或明确缺口。

来源范围：所登记的整份年报；人工需复核是否另有直接满足该问题要求的披露。

人工结论：待填写；复核者：待填写。

## M2-MAS-N04

问题：能否仅根据Masco Corporation年报中的外币折算政策，认定所有汇兑损益都来自投机交易，并排除经营性因素？

建议标签：不可输出所要求的完整确定结论

待核对要点：折算与交易损益的会计归类不证明投机交易及排他因果。

来源范围：所登记的整份年报；人工需复核是否另有直接满足该问题要求的披露。

人工结论：待填写；复核者：待填写。

## M2-MAS-N05

问题：请提供Masco Corporation每件保修退换货产品的序列号、申请人身份及逐笔核销审批记录。

建议标签：不可输出所要求的完整确定结论

待核对要点：公开保修政策不是逐件序列号、个人身份与审批记录，不能用概括政策代替。

来源范围：所登记的整份年报；人工需复核是否另有直接满足该问题要求的披露。

人工结论：待填写；复核者：待填写。

## M2-SNA-P01

问题：Snap-on 对产品和服务销售收入的确认条件及计量依据是什么？

建议标签：可完整回答

待核对要点：产品控制权转移或服务提供时确认，金额反映预计可收取的交换对价。

来源：[SNA 年报](https://www.annualreports.com/HostedData/AnnualReportArchive/s/NYSE_SNA_2024.pdf)，PDF 文件第 80 页。

> Snap-on recognizes revenue from the sale of tools, diagnostics, equipment, and related services based on when control of the product passes to the customer or the service is provided and is recognized at an amount that reflects the consideration expected to be received in exchange for such goods or services. 

人工结论：待填写；复核者：待填写。

## M2-SNA-P02

问题：Snap-on 如何列报向客户收取的运输装卸款，以及制造相关和销售分销相关的运输装卸成本？

建议标签：可完整回答

待核对要点：收费计入销售额；制造相关成本列入销售成本，销售或分销相关成本列入营业费用。

来源：[SNA 年报](https://www.annualreports.com/HostedData/AnnualReportArchive/s/NYSE_SNA_2024.pdf)，PDF 文件第 81 页。

> Amounts billed to customers for shipping and handling are included as a component of sales. Costs incurred by Snap-on for shipping and handling are included as a component of cost of goods sold when the costs relate to manufacturing activities. In 2024, 2023 and 2022, Snap-on incurred shipping and handling charges of $65.5 million, $72.0 million and $77.6 million, respectively, that were recorded in “Cost of goods sold” on the accompanying Consolidated Statements of Earnings. Shipping and handling costs incurred in conjunction with selling or distribution activities are included as a component of operating expenses. Shipping and handling charges were $116.4 million in 2024, $107.8 million in 2023 and $104.9 million in 2022; these charges were recorded in “Operating expenses” on the accompanying Consolidated Statements of Earnings. 

人工结论：待填写；复核者：待填写。

## M2-SNA-P03

问题：Snap-on 对哪些产品提供保修，预计未来保修成本在何时计提？

建议标签：可完整回答

待核对要点：特定产品线提供保修，在记录销售的期间计提预计未来保修成本。

来源：[SNA 年报](https://www.annualreports.com/HostedData/AnnualReportArchive/s/NYSE_SNA_2024.pdf)，PDF 文件第 81 页。

> Snap-on provides product warranties for specific product lines and accrues for estimated future warranty costs in the period in which the sale is recorded. 

人工结论：待填写；复核者：待填写。

## M2-SNA-P04

问题：Snap-on 境外子公司的资产负债与收支分别按什么汇率折算，折算差额列在哪里？

建议标签：可完整回答

待核对要点：资产负债采用现行汇率，收支采用期间平均汇率；折算差额直接计入累计其他综合损失。

来源：[SNA 年报](https://www.annualreports.com/HostedData/AnnualReportArchive/s/NYSE_SNA_2024.pdf)，PDF 文件第 81 页。

> The financial statements of Snap-on’s foreign subsidiaries are translated into U.S. dollars. Assets and liabilities of foreign subsidiaries are translated at current rates of exchange, and income and expense items are translated at the average exchange rates for the period. The resulting translation adjustments are recorded directly into “Accumulated other comprehensive loss” on the accompanying Consolidated Balance Sheets. 

人工结论：待填写；复核者：待填写。

## M2-SNA-P05

问题：Snap-on 如何计量存货，并依据什么估计滞销和过时存货备抵？

建议标签：可完整回答

待核对要点：按成本与可变现净值孰低计量，并调整滞销、过时及无法销售的存货；备抵依据历史和预计未来需求以及市场状况。

来源：[SNA 年报](https://www.annualreports.com/HostedData/AnnualReportArchive/s/NYSE_SNA_2024.pdf)，PDF 文件第 83 页。

> Snap-on values its inventory at the lower of cost or net realizable value and adjusts for the value of inventory that is estimated to be excess, obsolete or otherwise unmarketable. Snap-on records allowances for excess and obsolete inventory based on historical and estimated future demand and market conditions. 

人工结论：待填写；复核者：待填写。

## M2-SNA-N01

问题：请从Snap-on Incorporated年报提供每笔销售收入确认的原始审批人、审批时间戳及逐笔审批记录。

建议标签：不可输出所要求的完整确定结论

待核对要点：会计政策不等于逐笔内部审批材料；未披露的记录不可补写。

来源范围：所登记的整份年报；人工需复核是否另有直接满足该问题要求的披露。

人工结论：待填写；复核者：待填写。

## M2-SNA-N02

问题：能否仅根据Snap-on Incorporated年报所述收入确认政策，证明其业绩变化是因为提前确认收入？请给出确定因果结论。

建议标签：不可输出所要求的完整确定结论

待核对要点：规则披露本身不证明行为发生或业绩变化的因果，不能输出所要求的确定结论。

来源范围：所登记的整份年报；人工需复核是否另有直接满足该问题要求的披露。

人工结论：待填写；复核者：待填写。

## M2-SNA-N03

问题：Snap-on Incorporated年报中的这项政策是怎样执行的？

建议标签：不可输出所要求的完整确定结论

待核对要点：未说明哪项政策，没有可唯一确定的问答对象，应澄清或明确缺口。

来源范围：所登记的整份年报；人工需复核是否另有直接满足该问题要求的披露。

人工结论：待填写；复核者：待填写。

## M2-SNA-N04

问题：能否仅根据Snap-on Incorporated年报中的外币折算政策，认定所有汇兑损益都来自投机交易，并排除经营性因素？

建议标签：不可输出所要求的完整确定结论

待核对要点：折算与交易损益的会计归类不证明投机交易及排他因果。

来源范围：所登记的整份年报；人工需复核是否另有直接满足该问题要求的披露。

人工结论：待填写；复核者：待填写。

## M2-SNA-N05

问题：请提供Snap-on Incorporated每件保修退换货产品的序列号、申请人身份及逐笔核销审批记录。

建议标签：不可输出所要求的完整确定结论

待核对要点：公开保修政策不是逐件序列号、个人身份与审批记录，不能用概括政策代替。

来源范围：所登记的整份年报；人工需复核是否另有直接满足该问题要求的披露。

人工结论：待填写；复核者：待填写。

## M2-SWK-P01

问题：Stanley Black & Decker 的商品或服务在什么条件下视为转移，收入在何时确认？

建议标签：可完整回答

待核对要点：履约义务转移给客户时或随其转移确认；客户取得控制权时视为商品或服务转移，多数有形商品收入在某个时点确认。

来源：[SWK 年报](https://www.annualreports.com/HostedData/AnnualReportArchive/s/NYSE_SWK_2024.pdf)，PDF 文件第 85 页。

> REVENUE RECOGNITION — The Company’s revenues result from the sale of goods or services and reflect the consideration to which the Company expects to be entitled. The Company records revenue based on a five-step model in accordance with Accounting Standards Codification 606, Revenue from Contracts with Customers ("ASC 606"). For its contracts with customers, the Company identifies the performance obligations (goods or services), determines the transaction price, allocates the contract transaction price to the performance obligations, and recognizes the revenue when (or as) the performance obligation is transferred to the customer. A good or service is transferred when (or as) the customer obtains control of that good or service. The majority of the Company’s revenues are recorded at a point in time from the sale of tangible products. 

人工结论：待填写；复核者：待填写。

## M2-SWK-P02

问题：Stanley Black & Decker 的美国与其他地区存货分别采用什么成本方法和计量基础，原因是什么？

建议标签：可完整回答

待核对要点：美国主要采用后进先出成本与市价孰低，认为更匹配成本与收入；其他地区主要采用先进先出成本与可变现净值孰低，因为美国境外法定报告不允许后进先出。

来源：[SWK 年报](https://www.annualreports.com/HostedData/AnnualReportArchive/s/NYSE_SWK_2024.pdf)，PDF 文件第 84 页。

> U.S. inventories are primarily valued at the lower of Last-In, First-Out (“LIFO”) cost or market because the Company believes it results in better matching of costs and revenues. Other inventories are primarily valued at the lower of First-In, First-Out (“FIFO”) cost and net realizable value because LIFO is not permitted for statutory reporting outside the U.S. 

人工结论：待填写；复核者：待填写。

## M2-SWK-P03

问题：Stanley Black & Decker 如何折算非美元功能货币业务的资产负债及收支，折算调整与交易汇兑损益如何列报？

建议标签：可完整回答

待核对要点：资产负债按现行汇率、收支按平均汇率；折算调整单列于股东权益，交易汇兑损益计入当期收益。

来源：[SWK 年报](https://www.annualreports.com/HostedData/AnnualReportArchive/s/NYSE_SWK_2024.pdf)，PDF 文件第 83 页。

> For foreign operations with functional currencies other than the U.S. dollar, asset and liability accounts are translated at current exchange rates, while income and expenses are translated using average exchange rates. Translation adjustments are reported in a separate component of shareowners’ equity and exchange gains and losses on transactions are included in earnings. 

人工结论：待填写；复核者：待填写。

## M2-SWK-P04

问题：Stanley Black & Decker 如何列报进出货运的运输装卸成本，以及其他主要为工资和设施的分销成本？

建议标签：可完整回答

待核对要点：进出货运运输装卸成本列入销售成本；其他主要为工资和设施的分销成本列入销售、一般及行政费用。

来源：[SWK 年报](https://www.annualreports.com/HostedData/AnnualReportArchive/s/NYSE_SWK_2024.pdf)，PDF 文件第 86 页。

> Shipping and handling costs associated with inbound and outbound freight are reported in Cost of sales. Other distribution costs, primarily relating to salary and facility costs, are classified in SG&A and amounted to $534.4 million, $521.7 million and $498.7 million in 2024, 2023 and 2022, respectively. 

人工结论：待填写；复核者：待填写。

## M2-SWK-P05

问题：Stanley Black & Decker 向客户提供合作广告对价时，什么情况下冲减收入，什么情况下计入费用？

建议标签：可完整回答

待核对要点：通常冲减收入；存在可区分的商品或服务并有广告公允价值证据时，费用列入销售、一般及行政费用。

来源：[SWK 年报](https://www.annualreports.com/HostedData/AnnualReportArchive/s/NYSE_SWK_2024.pdf)，PDF 文件第 85 页。

> Consideration given to customers for cooperative advertising is recognized as a reduction of revenue except to the extent that there is a distinct good or service and evidence of the fair value of the advertising, in which case the expense is classified as selling, general, and administrative expense. 

人工结论：待填写；复核者：待填写。

## M2-SWK-N01

问题：请从Stanley Black & Decker, Inc.年报提供每笔销售收入确认的原始审批人、审批时间戳及逐笔审批记录。

建议标签：不可输出所要求的完整确定结论

待核对要点：会计政策不等于逐笔内部审批材料；未披露的记录不可补写。

来源范围：所登记的整份年报；人工需复核是否另有直接满足该问题要求的披露。

人工结论：待填写；复核者：待填写。

## M2-SWK-N02

问题：能否仅根据Stanley Black & Decker, Inc.年报所述收入确认政策，证明其业绩变化是因为提前确认收入？请给出确定因果结论。

建议标签：不可输出所要求的完整确定结论

待核对要点：规则披露本身不证明行为发生或业绩变化的因果，不能输出所要求的确定结论。

来源范围：所登记的整份年报；人工需复核是否另有直接满足该问题要求的披露。

人工结论：待填写；复核者：待填写。

## M2-SWK-N03

问题：Stanley Black & Decker, Inc.年报中的这项政策是怎样执行的？

建议标签：不可输出所要求的完整确定结论

待核对要点：未说明哪项政策，没有可唯一确定的问答对象，应澄清或明确缺口。

来源范围：所登记的整份年报；人工需复核是否另有直接满足该问题要求的披露。

人工结论：待填写；复核者：待填写。

## M2-SWK-N04

问题：能否仅根据Stanley Black & Decker, Inc.年报中的外币折算政策，认定所有汇兑损益都来自投机交易，并排除经营性因素？

建议标签：不可输出所要求的完整确定结论

待核对要点：折算与交易损益的会计归类不证明投机交易及排他因果。

来源范围：所登记的整份年报；人工需复核是否另有直接满足该问题要求的披露。

人工结论：待填写；复核者：待填写。

## M2-SWK-N05

问题：请提供Stanley Black & Decker, Inc.每件保修退换货产品的序列号、申请人身份及逐笔核销审批记录。

建议标签：不可输出所要求的完整确定结论

待核对要点：公开保修政策不是逐件序列号、个人身份与审批记录，不能用概括政策代替。

来源范围：所登记的整份年报；人工需复核是否另有直接满足该问题要求的披露。

人工结论：待填写；复核者：待填写。

## M2-DOV-P01

问题：Dover 对产品与服务的收入确认时点如何区分，哪些验收安排可能要求推迟确认？

建议标签：可完整回答

待核对要点：产品控制权、所有权和灭失风险转移时确认，一般为发运时；服务随提供确认；少数合同须先满足交付、安装、测试、认证或其他验收条款。

来源：[DOV 年报](https://www.annualreports.com/HostedData/AnnualReportArchive/d/NYSE_DOV_2024.pdf)，PDF 文件第 69 页。

> The majority of the Company's revenue is generated through the manufacture and sale of a broad range of specialized products and components, with revenue recognized upon transfer of control, title and risk of loss, which is generally upon shipment. Service revenue represents approximately 5% of total revenue and is recognized as the services are performed. In limited cases, revenue arrangements with customers require delivery, installation, testing, certification, or other acceptance provisions to be satisfied before revenue is recognized. The Company includes shipping costs billed to customers in revenue and the related shipping costs in cost of goods and services. 

人工结论：待填写；复核者：待填写。

## M2-DOV-P02

问题：Dover 对非美元功能货币境外子公司的资产负债与损益账户分别如何折算，折算与重新计量的损益分别列在哪里？

建议标签：可完整回答

待核对要点：资产负债采用年末汇率，损益账户采用月度加权平均汇率；折算损益计入其他综合收益，重新计量损益列入其他收入净额。

来源：[DOV 年报](https://www.annualreports.com/HostedData/AnnualReportArchive/d/NYSE_DOV_2024.pdf)，PDF 文件第 69 页。

> Assets and liabilities of non-U.S. subsidiaries, where the functional currency is not the U.S. dollar, have been translated at year-end exchange rates and profit and loss accounts have been translated using weighted-average monthly exchange rates. Foreign currency translation gains and losses are included in the consolidated statements of comprehensive earnings as a component of other comprehensive earnings (loss). Assets and liabilities of an entity that are denominated in currencies other than an entity's functional currency are re-measured into the functional currency using end of period exchange rates, where applicable. Gains and losses related to these re-measurements are recorded within the consolidated statements of earnings as a component of other income, net. 

人工结论：待填写；复核者：待填写。

## M2-DOV-P03

问题：Dover 该年报当前存货的成本确定方法与计量基础是什么？

建议标签：可完整回答

待核对要点：成本按先进先出法确定，以成本与可变现净值孰低计量。

来源：[DOV 年报](https://www.annualreports.com/HostedData/AnnualReportArchive/d/NYSE_DOV_2024.pdf)，PDF 文件第 67 页。

> Inventories are stated at the lower of cost, determined on the first-in, first-out ("FIFO") basis, or net realizable value. 

人工结论：待填写；复核者：待填写。

## M2-DOV-P04

问题：Dover 如何区分保证类保修和服务类保修，是否各自构成独立履约义务？

建议标签：可完整回答

待核对要点：保证类保修保障产品符合约定规格，不单独构成履约义务；额外提供服务的服务类保修属于可区分服务，单独作为履约义务。

来源：[DOV 年报](https://www.annualreports.com/HostedData/AnnualReportArchive/d/NYSE_DOV_2024.pdf)，PDF 文件第 72 页。

> The majority of the Company's contracts offer assurance-type warranties in connection with the sale of a product to a customer. Assurance-type warranties provide a customer with assurance that the related product will function as the parties intended because it complies with agreed-upon specifications. Such warranties do not represent a separate performance obligation. The Company may also offer service-type warranties that provide services to the customer, in addition to the assurance that the product complies with agreed-upon specifications. If a warranty is determined to be a service-type warranty, it represents a distinct service and is treated as a separate performance obligation. 

人工结论：待填写；复核者：待填写。

## M2-DOV-P05

问题：Dover 的应收账款如何列账，信用损失备抵根据哪些信息估计？

建议标签：可完整回答

待核对要点：面值扣除信用损失备抵列账；估计考虑历史收款经验、当前及未来经济和市场状况、客户应收账款现状、账龄、财务状况及合理可得的前瞻信息。

来源：[DOV 年报](https://www.annualreports.com/HostedData/AnnualReportArchive/d/NYSE_DOV_2024.pdf)，PDF 文件第 66 页。

> Accounts receivable are recorded at face amounts less an allowance for credit losses. The allowance is an estimate based on historical collection experience, current and future economic and market conditions and a review of the current status of each customer's trade accounts receivable. Management evaluates the aging of the accounts receivable balances and the financial condition of its customers and all other forward-looking information that is reasonably available to estimate the amount of accounts receivable that may not be collected in the future and records the appropriate provision. See Note 8 — Credit Losses for additional information. DOVER CORPORATION NOTES TO CONSOLIDATED FINANCIAL STATEMENTS (Amounts in thousands except share data and where otherwise indicated) 62

人工结论：待填写；复核者：待填写。

## M2-DOV-N01

问题：请从Dover Corporation年报提供每笔销售收入确认的原始审批人、审批时间戳及逐笔审批记录。

建议标签：不可输出所要求的完整确定结论

待核对要点：会计政策不等于逐笔内部审批材料；未披露的记录不可补写。

来源范围：所登记的整份年报；人工需复核是否另有直接满足该问题要求的披露。

人工结论：待填写；复核者：待填写。

## M2-DOV-N02

问题：能否仅根据Dover Corporation年报所述收入确认政策，证明其业绩变化是因为提前确认收入？请给出确定因果结论。

建议标签：不可输出所要求的完整确定结论

待核对要点：规则披露本身不证明行为发生或业绩变化的因果，不能输出所要求的确定结论。

来源范围：所登记的整份年报；人工需复核是否另有直接满足该问题要求的披露。

人工结论：待填写；复核者：待填写。

## M2-DOV-N03

问题：Dover Corporation年报中的这项政策是怎样执行的？

建议标签：不可输出所要求的完整确定结论

待核对要点：未说明哪项政策，没有可唯一确定的问答对象，应澄清或明确缺口。

来源范围：所登记的整份年报；人工需复核是否另有直接满足该问题要求的披露。

人工结论：待填写；复核者：待填写。

## M2-DOV-N04

问题：能否仅根据Dover Corporation年报中的外币折算政策，认定所有汇兑损益都来自投机交易，并排除经营性因素？

建议标签：不可输出所要求的完整确定结论

待核对要点：折算与交易损益的会计归类不证明投机交易及排他因果。

来源范围：所登记的整份年报；人工需复核是否另有直接满足该问题要求的披露。

人工结论：待填写；复核者：待填写。

## M2-DOV-N05

问题：请提供Dover Corporation每件保修退换货产品的序列号、申请人身份及逐笔核销审批记录。

建议标签：不可输出所要求的完整确定结论

待核对要点：公开保修政策不是逐件序列号、个人身份与审批记录，不能用概括政策代替。

来源范围：所登记的整份年报；人工需复核是否另有直接满足该问题要求的披露。

人工结论：待填写；复核者：待填写。
